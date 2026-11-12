"""
`/api/ki` - der Chat: Unterhaltungen, Modelle, Antwort als Strom.

Nur mit Sitzung, nie mit einem API-Schluessel (`register_router(…, session_only=True)`): jede
Anfrage geht auf Kosten eines fremden Dienstes und traegt, was jemand schreibt, nach aussen. Dazu
das Recht `ki.chat` (Einstellungen → Gruppen; Administratoren haben es), CSRF wie ueberall.
Jedes Konto sieht nur seine eigenen Unterhaltungen - eine fremde ist 404, nicht 403.

Der Strom (`POST /chat`) spricht das Format „UI Message Stream“ des AI SDK (`ui_stream.py`).
Schliesst der Browser die Verbindung (Stopp, Seite zu), beendet Django den Generator; was bis
dahin kam, wird gespeichert, und die Verbindung zum Dienst geht zu. Auch wenn der Strom nie
begann: dann raeumt `close()` der Antwort auf (Dienst zu, Platz des Kontos frei), denn ein
ungestarteter Generator laeuft sein `finally` nicht.

Ein Modell aus dem Rumpf gilt nur, wenn der Dienst es anbietet (`list_models`) - sonst koennte ein
Konto ein Modell waehlen, das der Admin nicht vorgesehen hat.

Neben den Modellen (KI 1.1): Antwortwege einer Erweiterung (`engines.py`, etwa die Agenten von
`ki.n8n`). Ihre Kennungen werden **vor** der Verbindung `ki` geprueft (`_engine`) - ein Agent
braucht keinen KI-Dienst, und ein abgeschalteter faellt nie still auf ein Modell zurueck.
"""

import logging
import re
import uuid
from datetime import timedelta

from django.core.cache import cache
from django.http import StreamingHttpResponse
from django.utils import timezone, translation
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.registry.rights import has_right, require_right

from . import engines, limits, suggest, tools, ui_stream
from .gateway import GatewayError, list_models, stream_chat, too_slow
from .models import Conversation, KiSettings, Message, ToolCall
from .providers import access_for, resolve_for

log = logging.getLogger(__name__)

router = Router(auth=django_auth)

RIGHT = "ki.chat"
#: Die Bremse je Konto - so viele Fragen in der Minute und in der Stunde.
PER_MINUTE = 10
PER_HOUR = 120
#: So lang darf eine Frage sein (Zeichen).
MAX_TEXT = 20_000
#: So viele der letzten Nachrichten gehen hoechstens als Verlauf mit - dazu die Grenze in Zeichen
#: (`limits.history_chars`, KI → Einstellungen): aeltere fallen weg, statt dass die Frage scheitert.
HISTORY = 40
TITLE_LENGTH = 60
#: So viele Antworten darf ein Konto zugleich abholen - jede haelt einen Faden des Servers.
PARALLEL = 2
#: Mehr Text hat eine Antwort nicht; dann endet der Strom.
MAX_ANSWER = 200_000


def _gateway_error(error: GatewayError) -> HttpError:
    # Nicht 502: die Seite hielte sonst den eigenen Server fuer weg (`core/frontend/api/http.ts`).
    return HttpError(429 if error.status == 429 else 424, str(error))


def _own(request, conversation_id) -> Conversation:
    try:
        pk = uuid.UUID(str(conversation_id))
    except ValueError:
        pk = None
    conversation = Conversation.objects.filter(pk=pk, user=request.user).first() if pk else None
    if conversation is None:
        raise HttpError(404, tr("Diese Unterhaltung gibt es nicht."))
    return conversation


def _info(conversation: Conversation) -> dict:
    return {"id": str(conversation.id), "title": conversation.title, "model": conversation.model,
            "created_at": conversation.created_at.isoformat(), "updated_at": conversation.updated_at.isoformat()}


def title_from(text: str) -> str:
    """Der Titel aus der ersten Nachricht: eine Zeile, hoechstens 60 Zeichen."""
    line = re.sub(r"\s+", " ", text).strip()
    return line if len(line) <= TITLE_LENGTH else line[: TITLE_LENGTH - 1].rstrip() + "…"


def _engine(request, model_id: str):
    """
    Der Antwortweg dieser Kennung, geprueft (KI 1.1) - oder `None`: dann ist es ein Modell.
    Abgeschaltet 409, fuer dieses Konto nicht vorgesehen 403 - beides, ohne den Dienst zu fragen.
    """
    engine = engines.find(model_id)
    if engine is None:
        return None
    if not engines.active(engine):
        raise HttpError(409, tr("Dieser Agent ist abgeschaltet."))
    if engines.choice_for(engine, request.user, model_id) is None:
        raise HttpError(403, tr("Diesen Agenten darfst du nicht nutzen."))
    return engine


def _access_or_error(request):
    access = access_for(request.user)
    if access is None:
        raise HttpError(409, tr("Der Chat ist noch nicht eingerichtet - ein Administrator wählt die Verbindung in den Einstellungen der KI."))
    return access


def _asked(user, since) -> int:
    """Fragen an den Dienst seit `since`: jede Frage und jede Runde mit Werkzeugen (KI 0.4)."""
    recent = Message.objects.filter(user=user, created_at__gte=since)
    return (recent.filter(role=Message.USER).count()
            + recent.filter(role=Message.ASSISTANT, tool_calls__isnull=False).distinct().count())


def _over_limit(user, *, extra: int = 0) -> bool:
    now = timezone.now()
    return (_asked(user, now - timedelta(minutes=1)) >= PER_MINUTE + extra
            or _asked(user, now - timedelta(hours=1)) >= PER_HOUR + extra)


def _counted(name: str, user) -> bool:
    """
    Zaehlt eine Frage in der Datenbank (`throttle.too_often`) - Loeschen von Unterhaltungen setzt nichts
    zurueck, und es gilt fuer alle Prozesse des Servers. True: mehr als erlaubt.
    """
    from core.backend.accounts import throttle

    minute = throttle.too_often(f"ki:{name}:{user.pk}:m", PER_MINUTE, timedelta(minutes=1))
    hour = throttle.too_often(f"ki:{name}:{user.pk}:h", PER_HOUR, timedelta(hours=1))
    return minute or hour


def _throttle(user) -> None:
    # Die gespeicherten Fragen (mit den Runden der Werkzeuge) und ein Zaehler, den Loeschen nicht zuruecksetzt.
    if _over_limit(user) or _counted("chat", user):
        raise HttpError(429, tr("Zu viele Fragen in kurzer Zeit - bitte warte einen Moment."))


def _daily_message() -> str:
    return tr("Deine Grenze für die KI ist für heute erreicht - morgen geht es weiter.")


def _daily(user) -> None:
    """Die Grenze je Konto und Tag (`limits.take`, KI 1.0) - zaehlt die Anfrage, wenn sie noch geht."""
    if not limits.take(user):
        raise HttpError(429, _daily_message())


def _next_round(user, deadline: float) -> None:
    """Vor jeder weiteren Runde mit Werkzeugen: Zeit, Bremse und Tagesgrenze - im Strom als Fehler."""
    if limits.past(deadline):
        raise too_slow()
    if _over_limit(user, extra=1):
        raise GatewayError(tr("Zu viele Fragen in kurzer Zeit - bitte warte einen Moment."))
    if not limits.take(user):
        raise GatewayError(_daily_message(), 429)


def _running_key(user) -> str:
    return f"ki:running:{user.pk}"


def _begin(user) -> None:
    """
    Hoechstens `PARALLEL` Antworten je Konto zugleich - sonst bindet ein Konto alle Faeden des
    Servers. Im Zwischenspeicher von Django - ohne gemeinsamen Cache je Arbeitsprozess (die Bremse der
    Fragen zaehlt dagegen in der Datenbank, `_counted`).
    """
    key = _running_key(user)
    # So lange haelt der Platz hoechstens, auch wenn ein Prozess stirbt: die Laufzeit einer Antwort und etwas mehr.
    seconds = limits.answer_seconds() + 60
    cache.add(key, 0, seconds)
    try:
        running = cache.incr(key)
    except ValueError:  # gerade abgelaufen
        cache.set(key, 1, seconds)
        running = 1
    if running > PARALLEL:
        _end(user)
        raise HttpError(429, tr("Es laufen schon {count} Antworten - warte, bis eine fertig ist.", count=PARALLEL))


def _end(user) -> None:
    try:
        cache.decr(_running_key(user))
    except ValueError:
        pass


@router.get("/status")
def status(request):
    """Ob der Chat fuer dieses Konto geht - der Knopf unten rechts erscheint nur dann. Ohne Daten."""
    allowed = has_right(request.user, RIGHT)
    ready = allowed and (access_for(request.user) is not None or bool(engines.choices_for(request.user)))
    return {"allowed": allowed, "ready": ready, "admin": bool(request.user.is_staff)}


@router.get("/conversations")
def conversations(request):
    require_right(request.user, RIGHT)
    return {"conversations": [_info(c) for c in Conversation.objects.filter(user=request.user)[:500]]}


@router.post("/conversations")
def create_conversation(request, body: dict = Body(...)):
    require_right(request.user, RIGHT)
    model = _offered(request, str(body.get("model") or ""))
    conversation = Conversation.objects.create(user=request.user, title=str(body.get("title") or "")[:200],
                                               model=model)
    return _info(conversation)


@router.get("/conversations/{conversation_id}")
def conversation(request, conversation_id: str):
    require_right(request.user, RIGHT)
    found = _own(request, conversation_id)
    return {**_info(found), "tool_connections": tools.selected(request.user, found.tool_connections), "messages": [
        {"id": str(m.id), "role": m.role, "content": m.content, "created_at": m.created_at.isoformat(),
         **({"tools": [tools.ui(c) for c in m.tool_calls.all()]} if m.role == Message.ASSISTANT else {})}
        for m in found.messages.prefetch_related("tool_calls")
    ]}


@router.patch("/conversations/{conversation_id}")
def change_conversation(request, conversation_id: str, body: dict = Body(...)):
    """Umbenennen oder ein anderes Modell waehlen."""
    require_right(request.user, RIGHT)
    found = _own(request, conversation_id)
    if "title" in body:
        title = re.sub(r"\s+", " ", str(body.get("title") or "")).strip()[:200]
        if not title:
            raise HttpError(400, tr("Der Titel fehlt."))
        found.title = title
    if "model" in body:
        found.model = _offered(request, str(body.get("model") or ""))
    found.save()
    return _info(found)


@router.delete("/conversations/{conversation_id}")
def delete_conversation(request, conversation_id: str):
    require_right(request.user, RIGHT)
    _own(request, conversation_id).delete()
    return {"ok": True}


@router.get("/models")
def models(request):
    """
    Die Modelle des Dienstes (`/v1/models`) und die Vorgabe der Verbindung - dazu die Agenten
    (`agents`, KI 1.1), wenn es fuer dieses Konto welche gibt. Mit Agenten geht es auch ohne
    KI-Dienst oder wenn er nicht antwortet: dann ist nur die Liste der Modelle leer.
    """
    require_right(request.user, RIGHT)
    agents = [choice.public() for choice in engines.choices_for(request.user)]
    extra = {"agents": agents} if agents else {}
    access = access_for(request.user)
    if access is None:
        if not agents:
            _access_or_error(request)
        return {"models": [], "default": "", **extra}
    try:
        found = list_models(access)
    except GatewayError as error:
        if not agents:
            raise _gateway_error(error) from error
        log.warning("KI: Modelle nicht abrufbar, nur Agenten: %s", error)
        found = []
    return {"models": found, "default": access.model or (found[0] if found else ""), **extra}


@router.post("/chat")
def chat(request, body: dict = Body(...)):
    """
    Eine Frage stellen; die Antwort kommt als Strom. `{text, conversation_id?, model?, connections?}` -
    ohne `conversation_id` beginnt eine neue Unterhaltung; ihre Kennung steht in `start.messageMetadata`.
    `connections` (KI 0.4): die MCP-Verbindungen, deren Werkzeuge mitlaufen - gemerkt an der Unterhaltung.
    """
    require_right(request.user, RIGHT)
    text = str(body.get("text") or "").strip()
    if not text:
        raise HttpError(400, tr("Die Nachricht ist leer."))
    if len(text) > MAX_TEXT:
        raise HttpError(400, tr("Die Nachricht ist zu lang (höchstens {max} Zeichen).", max=MAX_TEXT))
    found = _own(request, body["conversation_id"]) if body.get("conversation_id") else None
    asked = str(body.get("model") or "").strip()[:200]
    target = asked or (found.model if found else "")
    engine = _engine(request, target) if target else None
    access = None if engine else _access_or_error(request)
    _throttle(request.user)
    _daily(request.user)
    _begin(request.user)
    try:
        if engine is not None:
            return _answer_engine(request, text, found, engine, target, body)
        return _answer(request, text, found, access, body)
    except BaseException:
        _end(request.user)
        raise


def _available(access) -> list[str]:
    try:
        return list_models(access)
    except GatewayError as error:
        raise _gateway_error(error) from error


def _offered(request, wanted: str) -> str:
    """Ein Modell, das ein Konto speichern will: leer, die Vorgabe oder eines des Dienstes - sonst 400."""
    wanted = wanted.strip()[:200]
    if not wanted:
        return ""
    if _engine(request, wanted) is not None:
        return wanted
    access = _access_or_error(request)
    if wanted != access.model and wanted not in _available(access):
        raise HttpError(400, tr("Dieses Modell kennt der KI-Dienst nicht."))
    return wanted


def _model(access, wanted: str = "", *, strict: bool = True) -> str:
    """
    Das gewuenschte Modell, wenn der Dienst es anbietet, sonst die Vorgabe der Verbindung, sonst
    das erste des Dienstes. `strict`: ein unbekanntes gewuenschtes Modell ist 400 (aus dem Rumpf);
    sonst (gespeichert an der Unterhaltung) gilt die Vorgabe.
    """
    wanted = wanted.strip()[:200]
    if wanted and (wanted == access.model or wanted in _available(access)):
        return wanted
    if wanted and strict:
        raise HttpError(400, tr("Dieses Modell kennt der KI-Dienst nicht."))
    if access.model:
        return access.model
    available = _available(access)
    if not available:
        raise HttpError(409, tr("Der KI-Dienst bietet kein Modell an."))
    return available[0]


def _streaming(events) -> StreamingHttpResponse:
    response = StreamingHttpResponse(events, content_type="text/event-stream; charset=utf-8")
    response[ui_stream.HEADER] = ui_stream.VERSION
    response["Cache-Control"] = "no-cache"
    # nginx und Co.: nicht puffern (Caddy reicht `text/event-stream` von selbst sofort durch).
    response["X-Accel-Buffering"] = "no"
    return response


def fit(rows: list[Message], budget: int) -> list[Message]:
    """
    Der Verlauf in der Grenze von `budget` Zeichen (KI 1.0): die aeltesten Nachrichten fallen weg -
    nie die letzte Frage und nie die neueste Nachricht, die Frage scheitert also nicht. Eine Antwort
    mit Werkzeugen faellt ganz weg (mit ihren Ergebnissen), damit `tool` nie ohne Aufruf dasteht.
    """
    sizes = [tools.size_for_model(row) for row in rows]
    total = sum(sizes)
    last_question = max((i for i, row in enumerate(rows) if row.role == Message.USER), default=None)
    dropped: set[int] = set()
    for index in range(len(rows) - 1):
        if total <= budget:
            break
        if index == last_question:
            continue
        dropped.add(index)
        total -= sizes[index]
    return [row for index, row in enumerate(rows) if index not in dropped]


def _history(conversation: Conversation, box) -> list[dict]:
    """Die letzten Nachrichten fuer das Modell - mit Werkzeugen als `tool_calls` und Rolle `tool` (KI 0.4)."""
    rows = list(reversed(conversation.messages.order_by("-created_at").prefetch_related("tool_calls")[:HISTORY]))
    messages = tools.history(fit(rows, limits.history_chars()))
    if box or any(m.get("role") == "tool" for m in messages):
        messages.insert(0, {"role": "system", "content": tools.system_prompt()})
    return messages


def _plain_history(conversation: Conversation, reserved: int) -> list[dict]:
    """
    Der Verlauf fuer einen Antwortweg (KI 1.1): nur Fragen und Antworten als Text, in der Grenze
    von `history_chars` abzueglich der aktuellen Frage (`reserved`). Nie der System-Prompt, nie
    Aufrufe oder Ergebnisse von Werkzeugen - auch nicht aus der Zeit, als ein Modell antwortete.
    """
    rows = list(reversed(conversation.messages.filter(role__in=(Message.USER, Message.ASSISTANT))
                         .order_by("-created_at")[:HISTORY]))
    rows = fit(rows, max(0, limits.history_chars() - reserved))
    return [{"role": row.role, "content": row.content} for row in rows if row.content]


def _save(conversation, user, message_id, text: str) -> Message:
    message = Message.objects.create(id=message_id, conversation=conversation, user=user, role=Message.ASSISTANT,
                                     content=text)
    Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
    return message


def _rounds(*, user, conversation, access, model, box, pieces, message_id, holder, deadline, rounds_done=0):
    """
    Die Runden einer Antwort als Teile des Stroms: Text des Modells, dann seine Werkzeugaufrufe
    (`data-tool`), dann die naechste Runde - bis das Modell ohne Werkzeug antwortet, ein aenderndes
    Werkzeug auf Bestaetigung wartet oder `MAX_ROUNDS` erreicht ist (dann ohne Werkzeuge). Jede
    Runde wird gespeichert, auch abgebrochen. Jede weitere Runde zaehlt fuer die Bremse und die
    Tagesgrenze; alle Runden zusammen enden nach `deadline` (KI 1.0).
    """
    size = 0
    while True:
        holder["pieces"] = pieces
        part = f"text-{message_id}"
        received: list[str] = []
        calls: list[dict] = []
        opened, failed = False, None
        try:
            try:
                for piece in pieces:
                    if not opened:
                        opened = True
                        yield ui_stream.text_start(part)
                    received.append(piece)
                    yield ui_stream.text_delta(part, piece)
                    size += len(piece)
                    if size > MAX_ANSWER:
                        raise GatewayError(tr("Die Antwort wurde zu lang und ist hier abgeschnitten."))
                    if limits.past(deadline):
                        raise too_slow()
                calls = pieces.tool_calls if box else []
            except GatewayError as error:
                failed = error
        finally:
            # Auch beim Abbruch durch den Browser (`GeneratorExit`): Dienst zu, Gesagtes sichern.
            pieces.close()
            limits.add_tokens(user, pieces.tokens)
            message = _save(conversation, user, message_id, "".join(received)) if received or calls else None
        if opened:
            yield ui_stream.text_end(part)
        if failed is not None:
            raise failed
        if not calls or message is None:
            return
        for call in tools.execute(user, message, calls, box):
            yield ui_stream.data("tool", str(call.pk), tools.ui(call))
        if message.tool_calls.filter(status=ToolCall.PENDING).exists():
            return
        rounds_done += 1
        _next_round(user, deadline)
        history = _history(conversation, box)
        offer = box.definitions if rounds_done < tools.MAX_ROUNDS else None
        if offer is None:
            history.append({"role": "system", "content": tr("Keine weiteren Werkzeuge - antworte jetzt mit dem, was du hast.")})
        message_id = uuid.uuid4()
        pieces = stream_chat(access, model, history, offer, deadline=deadline)


def _answer(request, text: str, found, access, body: dict):
    """Frage speichern, den Dienst fragen und die Antwort als Strom zurueckgeben (siehe `chat`)."""
    deadline = limits.deadline()
    asked = str(body.get("model") or "").strip()
    model = _model(access, asked) if asked else _model(access, found.model if found else "", strict=False)

    created = found is None
    conversation = found or Conversation.objects.create(user=request.user, title=title_from(text), model=model)
    if not conversation.title:
        conversation.title = title_from(text)
    if asked or conversation.model != model:
        conversation.model = model
    if "connections" in body:
        conversation.tool_connections = tools.selected(request.user, body.get("connections"))
    conversation.save()
    # Eine neue Frage: was noch auf Bestaetigung wartet, gilt nicht mehr.
    tools.expire_pending(conversation)
    question = Message.objects.create(conversation=conversation, user=request.user, role=Message.USER, content=text)
    box = tools.toolbox(request.user, conversation.tool_connections)

    try:
        pieces = stream_chat(access, model, _history(conversation, box), box.definitions or None, deadline=deadline)
    except GatewayError as error:
        # Nichts gesagt: die Frage nicht stehen lassen, eine neue leere Unterhaltung auch nicht.
        question.delete()
        if created:
            conversation.delete()
        raise _gateway_error(error) from error

    answer_id = uuid.uuid4()
    meta = {"conversation": str(conversation.id), "title": conversation.title, "model": model}
    return _stream(request.user, meta, str(answer_id), lambda holder: _rounds(
        user=request.user, conversation=conversation, access=access, model=model, box=box, pieces=pieces,
        message_id=answer_id, holder=holder, deadline=deadline), {"pieces": pieces})


def _answer_engine(request, text: str, found, engine, choice: str, body: dict):
    """
    Wie `_answer`, aber ueber einen Antwortweg (KI 1.1): ohne Werkzeuge der WebSuite, mit dem
    Verlauf als Text. Antwortet der Dienst nicht, bleibt weder die Frage noch eine neue Unterhaltung.
    """
    deadline = limits.deadline()
    created = found is None
    conversation = found or Conversation.objects.create(user=request.user, title=title_from(text), model=choice)
    if not conversation.title:
        conversation.title = title_from(text)
    conversation.model = choice
    conversation.save()
    tools.expire_pending(conversation)
    earlier = _plain_history(conversation, len(text))
    question = Message.objects.create(conversation=conversation, user=request.user, role=Message.USER, content=text)
    ask = engines.Ask(user=request.user, choice=choice, conversation_id=str(conversation.id), question=text,
                      history=earlier, deadline=deadline, request_id=str(uuid.uuid4()))
    try:
        pieces = engine.stream(ask)
    except GatewayError as error:
        question.delete()
        if created:
            conversation.delete()
        raise _gateway_error(error) from error

    answer_id = uuid.uuid4()
    meta = {"conversation": str(conversation.id), "title": conversation.title, "model": choice}
    return _stream(request.user, meta, str(answer_id), lambda holder: _rounds(
        user=request.user, conversation=conversation, access=None, model=choice, box=None, pieces=pieces,
        message_id=answer_id, holder=holder, deadline=deadline), {"pieces": pieces})


def _stream(user, meta: dict, message_id: str | None, body, holder: dict, *, counted: bool = True):
    """
    Der Strom einer Antwort: `start`, was `body(holder)` liefert, `finish`. Dienst zu und Platz des
    Kontos frei genau einmal - aus dem Strom oder aus `close()` der Antwort (`counted`: `_begin` lief).
    """
    language = translation.get_language()
    finished = False

    def cleanup():
        nonlocal finished
        if finished:
            return
        finished = True
        try:
            if holder.get("pieces") is not None:
                holder["pieces"].close()
        finally:
            if counted:
                _end(user)

    def events():
        with translation.override(language):
            try:
                yield ui_stream.start(message_id, meta)
                yield from body(holder)
                yield ui_stream.finish(meta)
            except GatewayError as error:
                yield ui_stream.error(str(error))
            finally:
                cleanup()
            yield ui_stream.done()

    response = _streaming(events())
    # Schliesst Django die Antwort, bevor der Strom begann, liefe kein `finally` in `events()`.
    response._resource_closers.append(cleanup)
    return response


# --- Werkzeuge im Chat (KI 0.4) ----------------------------------------------------------------


@router.get("/tools")
def tool_connections(request):
    """Die MCP-Verbindungen mit Werkzeugen fuer dieses Konto - fuer die Auswahl im Chat."""
    require_right(request.user, RIGHT)
    return {"connections": tools.available(request.user)}


@router.post("/chat/confirm")
def confirm(request, body: dict = Body(...)):
    """
    Ein aenderndes Werkzeug ausfuehren oder abbrechen - `{conversation_id, call, action: run|cancel}`.

    Gilt nur fuer einen Aufruf, der am Server wartet (`ToolCall` `pending`): in dieser Unterhaltung,
    von diesem Konto, nicht verfallen, genau einmal. Was der Browser sonst im Verlauf hat, zaehlt
    nicht. Nach dem Ausfuehren geht die Antwort als Strom weiter wie im Chat.
    """
    require_right(request.user, RIGHT)
    conversation = _own(request, body.get("conversation_id"))
    action = str(body.get("action") or "")
    if action not in ("run", "cancel"):
        raise HttpError(400, tr("Das gibt es nicht."))
    if action == "run" and engines.find(conversation.model) is not None:
        # Ein Agent antwortet ohne Werkzeuge der WebSuite - eine alte Bestaetigung laeuft nicht mehr.
        raise HttpError(409, tr("Diese Bestätigung gilt nicht mehr."))
    try:
        pk = uuid.UUID(str(body.get("call")))
    except ValueError:
        pk = None
    access = _access_or_error(request) if action == "run" else None
    if access is not None:
        _throttle(request.user)
        _daily(request.user)
    taken = pk is not None and ToolCall.objects.filter(
        pk=pk, conversation=conversation, user=request.user, status=ToolCall.PENDING, expires_at__gt=timezone.now(),
    ).update(status=ToolCall.RUNNING if access is not None else ToolCall.CANCELLED)
    if not taken:
        raise HttpError(409, tr("Diese Bestätigung gilt nicht mehr."))
    call = ToolCall.objects.get(pk=pk)
    meta = {"conversation": str(conversation.id), "title": conversation.title, "model": conversation.model}
    if access is None:
        return _stream(request.user, meta, None, lambda holder: iter([ui_stream.data("tool", str(call.pk), tools.ui(call))]),
                       {}, counted=False)

    try:
        _begin(request.user)
    except HttpError:
        # Schon zu viele Antworten zugleich: die Bestaetigung bleibt offen, statt fuer immer „laeuft“.
        ToolCall.objects.filter(pk=call.pk).update(status=ToolCall.PENDING)
        raise
    try:
        model = _model(access, conversation.model, strict=False)
    except BaseException:
        _end(request.user)
        ToolCall.objects.filter(pk=call.pk).update(status=ToolCall.PENDING)
        raise
    user = request.user
    deadline = limits.deadline()
    last_question = conversation.messages.filter(role=Message.USER).order_by("-created_at").first()
    rounds_done = Message.objects.filter(
        conversation=conversation, role=Message.ASSISTANT, tool_calls__isnull=False,
        created_at__gte=last_question.created_at if last_question else conversation.created_at,
    ).distinct().count()

    def body_of(holder):
        found = tools.resolve(call)
        arguments = tools._arguments(call.arguments)
        if found is None or arguments is None:
            tools._finish(call, ToolCall.ERROR, tr("Dieses Werkzeug gibt es hier nicht."))
        else:
            yield ui_stream.data("tool", str(call.pk), tools.ui(call))
            tools.run(user, call, *found, arguments, confirmed=True)
        yield ui_stream.data("tool", str(call.pk), tools.ui(call))
        box = tools.toolbox(user, conversation.tool_connections)
        if limits.past(deadline):
            raise too_slow()
        # Die Anfrage nach dem Werkzeug hat `_daily` oben schon gezaehlt.
        if _over_limit(user, extra=1):
            raise GatewayError(tr("Zu viele Fragen in kurzer Zeit - bitte warte einen Moment."))
        offer = box.definitions if rounds_done < tools.MAX_ROUNDS else None
        pieces = stream_chat(access, model, _history(conversation, box), offer or None, deadline=deadline)
        yield from _rounds(user=user, conversation=conversation, access=access, model=model, box=box, pieces=pieces,
                           message_id=uuid.uuid4(), holder=holder, deadline=deadline, rounds_done=rounds_done)

    return _stream(user, meta, None, body_of, {})


# --- Vorschlaege an Textfeldern (KI 0.2) ------------------------------------------------------
#
# Den Kontext liefert eine Erweiterung des Moduls, dem das Feld gehoert (`suggest.py`). Erst holt
# die Seite ihn (`/suggest/context`) und zeigt, was gesendet wuerde; `/suggest` baut ihn am Server
# noch einmal - was der Browser schickt, ist nur Art, Kennung, Feld, Schalter, Anweisung, Entwurf.
# Vorschlaege werden nicht gespeichert, auch nicht als Unterhaltung.

#: So lang darf die Anweisung sein (Zeichen).
MAX_INSTRUCTION = 500
#: So lang wird ein Vorschlag hoechstens.
MAX_SUGGESTION = 20_000


def _suggest_target(request, body: dict):
    """Anbieter, Feld, Schalter und Kontext - 404, wenn es den Kontext fuer dieses Konto nicht gibt."""
    kind, field = str(body.get("kind") or ""), str(body.get("field") or "")
    object_id = str(body.get("id") or "")[:100]
    provider = suggest.provider_for(kind, request.user)
    if provider is None or field not in provider.fields or not object_id:
        raise HttpError(404, tr("Dafür gibt es keinen Vorschlag."))
    options = body.get("options") if isinstance(body.get("options"), dict) else {}
    options = {o.name: bool(options.get(o.name)) for o in provider.options}
    context = suggest.build_context(provider, request.user, object_id, field, options)
    if context is None:
        raise HttpError(404, tr("Dafür gibt es keinen Vorschlag."))
    return provider, options, context


def _throttle_suggest(user) -> None:
    """Die Bremse des Chats fuer Vorschlaege - gezaehlt in der Datenbank, sie werden ja nicht gespeichert."""
    if _counted("suggest", user):
        raise HttpError(429, tr("Zu viele Fragen in kurzer Zeit - bitte warte einen Moment."))


@router.post("/suggest/context")
def suggest_context(request, body: dict = Body(...)):
    """Was fuer einen Vorschlag gesendet wuerde - `{kind, id, field, options}`. Fragt den Dienst nicht."""
    require_right(request.user, RIGHT)
    provider, options, context = _suggest_target(request, body)
    return {"title": context.title, "task": context.task, "text": context.text,
            "options": suggest.options_out(provider, options)}


@router.post("/suggest")
def suggestion(request, body: dict = Body(...)):
    """
    Ein Vorschlag fuer ein Textfeld, als Strom wie der Chat. `{kind, id, field, options?, instruction?,
    draft?}`; `draft` ist, was schon im Feld steht.
    """
    require_right(request.user, RIGHT)
    instruction = re.sub(r"\s+", " ", str(body.get("instruction") or "")).strip()
    if len(instruction) > MAX_INSTRUCTION:
        raise HttpError(400, tr("Die Anweisung ist zu lang (höchstens {max} Zeichen).", max=MAX_INSTRUCTION))
    draft = str(body.get("draft") or "")
    if len(draft) > MAX_TEXT:
        raise HttpError(400, tr("Die Nachricht ist zu lang (höchstens {max} Zeichen).", max=MAX_TEXT))
    _provider, _options, context = _suggest_target(request, body)
    access = _access_or_error(request)
    _throttle_suggest(request.user)
    _daily(request.user)
    _begin(request.user)
    deadline = limits.deadline()
    try:
        model = _model(access)
        pieces = stream_chat(access, model, suggest.messages_for(context, instruction=instruction, draft=draft),
                             deadline=deadline)
    except GatewayError as error:
        _end(request.user)
        raise _gateway_error(error) from error
    except BaseException:
        _end(request.user)
        raise

    answer_id = str(uuid.uuid4())
    language = translation.get_language()
    user = request.user

    def events():
        part = f"text-{answer_id}"
        size = 0
        with translation.override(language):
            try:
                yield ui_stream.start(answer_id)
                yield ui_stream.text_start(part)
                for piece in pieces:
                    yield ui_stream.text_delta(part, piece)
                    size += len(piece)
                    if size > MAX_SUGGESTION:
                        raise GatewayError(tr("Die Antwort wurde zu lang und ist hier abgeschnitten."))
                    if limits.past(deadline):
                        raise too_slow()
                yield ui_stream.text_end(part)
                yield ui_stream.finish()
            except GatewayError as error:
                yield ui_stream.text_end(part)
                yield ui_stream.error(str(error))
            finally:
                pieces.close()
                limits.add_tokens(user, pieces.tokens)
                _end(user)
            yield ui_stream.done()

    return _streaming(events())


# --- Einstellungen (nur Administratoren) ------------------------------------------------------


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Nur Administratoren dürfen das."))


def _active(user) -> dict | None:
    """Welcher Anbieter fuer dieses Konto gilt - Name und was er dazu sagt, nie Adresse oder Schluessel."""
    found = resolve_for(user)
    if found is None:
        return None
    provider, access = found
    return {"provider": provider.name, "label": provider.label() if provider.label else provider.name,
            "detail": access.detail}


def _limit_error(error: limits.LimitError) -> HttpError:
    return HttpError(400, tr("Bitte eine ganze Zahl von {low} bis {high} eingeben.", low=error.low, high=error.high))


@router.get("/settings")
def get_settings(request):
    _require_admin(request)
    return {"connection_id": KiSettings.load().connection_id, "active": _active(request.user),
            "limits": limits.settings_out()}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    """Verbindung und Grenzen (KI 1.0: `limits`) - nur, was im Rumpf steht; ein Wert ausserhalb der Spanne ist 400."""
    _require_admin(request)
    settings = KiSettings.load()
    if "connection_id" in body:
        settings.connection_id = str(body.get("connection_id") or "")[:36]
    wanted = body.get("limits") if isinstance(body.get("limits"), dict) else {}
    try:
        for name in limits.FIELDS:
            if name in wanted:
                setattr(settings, name, limits.clean(name, wanted[name]))
    except limits.LimitError as error:
        raise _limit_error(error) from error
    settings.save()
    return get_settings(request)


# --- Verbrauch (KI 1.0, nur Administratoren) ---------------------------------------------------


@router.get("/usage")
def usage(request):
    """Der Verbrauch je Konto heute und in sieben Tagen, mit eigener Grenze - fuer die Einstellungen."""
    _require_admin(request)
    from django.contrib.auth import get_user_model

    accounts = [user for user in get_user_model().objects.filter(is_active=True).order_by("username")[:500]
                if has_right(user, RIGHT)]
    return {**limits.overview(accounts), "limits": limits.settings_out()}


@router.put("/usage/{user_id}")
def put_usage(request, user_id: str, body: dict = Body(...)):
    """Eigene Grenzen eines Kontos - `{daily_requests, daily_tokens}`, `null`: die Vorgabe, 0: keine Grenze."""
    # Kennung als Text: erst die Pruefung auf Administratoren, dann die Kennung (sonst 422 fuer jeden).
    _require_admin(request)
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.filter(pk=int(user_id)).first() if user_id.isdigit() and len(user_id) < 12 else None
    if user is None:
        raise HttpError(404, tr("Dieses Konto gibt es nicht."))
    try:
        requests = limits.clean("daily_requests", body.get("daily_requests"), allow_none=True)
        tokens = limits.clean("daily_tokens", body.get("daily_tokens"), allow_none=True)
    except limits.LimitError as error:
        raise _limit_error(error) from error
    limits.set_account(user, requests, tokens)
    return {"ok": True}
