"""
Agenten ueber n8n (KI 1.1) - ein Agent ist eine Verbindung der Art `ki.n8n`.

- `url`: die Produktions-Adresse des Webhooks in n8n (https, ausser localhost - `check_url`).
- `secret`: das Token; geht als `Authorization: Bearer …` mit (in n8n: Webhook mit „Header Auth“).
- `options.description`: ein Satz fuer das Menue.
- `options.groups`: wer den Agenten sieht - Gruppennamen mit Komma, `*` alle mit `ki.chat`,
  leer oder `@admin` nur Administratoren (wie die Freigabe der MCP-Werkzeuge).

Der Aufruf geht ueber `core.backend.outbound` **ohne** `public_only`: ein Admin traegt n8n oft im
eigenen Netz ein (wie die Verbindung `ki`); Metadaten der Cloud und Link-Local bleiben gesperrt
(`check_never`). Was an n8n geht, baut der Server aus einer Erlaubnisliste (`payload`) - nie Name,
E-Mail, System-Prompt oder Ergebnisse von Werkzeugen.

Zwei Formen der Antwort, die erste Zeile entscheidet (n8n schickt beide als `application/json`):

- **Streaming** (Webhook „Streaming“, AI Agent „Enable Streaming“): je Zeile ein Ereignis
  `begin`/`item`/`end`/`error` mit `metadata.nodeId`. Gelesen wird bis zum ersten `item`, bevor der
  Chat antwortet - ein `error` davor ist ein Fehler vor der Antwort (die Frage bleibt nicht stehen).
  Danach nur die Stuecke des Knotens, der als erster eins schickte.
- **Am Stueck** (Respond to Webhook): `{"output": "…", "tokens"?: int}`, auch als Liste mit genau
  einem solchen Eintrag.

Gelesen wird mit Grenze in Bytes und mit der Frist des Chats; ein Fehlertext nennt nie Adresse,
Token oder was n8n geschickt hat - auch nicht den Text eines `error` (der kommt von n8n und dem Modell).
"""

import json
import logging
import uuid

import httpx

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, stream
from core.backend.platform.mcp_connections import clean_groups
from core.backend.registry.access import ADMINS, EVERYONE, user_groups
from modules.ki.public import Choice, GatewayError, Pieces, too_slow

log = logging.getLogger(__name__)

MODULE = "ki.n8n"
KIND = "ki.n8n"
PREFIX = "agent"
PURPOSE = "ki.n8n"
#: So viel darf n8n hoechstens schicken - die Antwort im Chat endet bei 200 000 Zeichen.
MAX_BYTES = 800_000
MAX_DESCRIPTION = 300


def groups_of(connection) -> list[str]:
    raw = str((connection.options or {}).get("groups") or "")
    return clean_groups([part for part in raw.split(",")])


def may_use(user, connection) -> bool:
    """Darf dieses Konto den Agenten sehen und fragen? Administratoren immer; leer heisst nur sie."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return False
    if getattr(user, "is_staff", False):
        return True
    groups = set(groups_of(connection))
    if EVERYONE in groups:
        return True
    return bool(groups - {ADMINS}) and bool(user_groups(user) & groups)


def _agents():
    from core.backend.platform.models import Connection

    return Connection.objects.filter(kind=KIND).order_by("label")


def choices(user) -> list[Choice]:
    """Die Agenten fuer dieses Konto - nur mit Adresse und Token, nie mit einem von beiden."""
    return [Choice(id=f"{PREFIX}:{c.pk}", label=c.label,
                   description=str((c.options or {}).get("description") or "")[:MAX_DESCRIPTION])
            for c in _agents() if c.url and c.secret and may_use(user, c)]


def payload(ask) -> dict:
    """Was an n8n geht - nur diese Felder. `sessionId`/`chatInput` wie beim Chat Trigger von n8n."""
    return {
        "action": "sendMessage",
        "sessionId": ask.conversation_id,
        "chatInput": ask.question,
        "history": [{"role": m["role"], "content": m["content"]} for m in ask.history
                    if m.get("role") in ("user", "assistant")],
        "metadata": {
            "requestId": ask.request_id,
            "agentId": ask.choice.partition(":")[2],
            "user": {"id": ask.user.pk, "language": _language()},
        },
    }


def _language() -> str:
    from django.utils import translation

    return (translation.get_language() or "de")[:2]


def _connection(choice: str):
    try:
        pk = uuid.UUID(choice.partition(":")[2])
    except ValueError:
        return None
    return _agents().filter(pk=pk).first()


#: Die Ereignisse des Streaming von n8n (gemessen an 2.44.5).
EVENTS = ("begin", "item", "end", "error")


def _unreadable() -> GatewayError:
    return GatewayError(tr("Der Agent hat keine lesbare Antwort geschickt."))


def _broken() -> GatewayError:
    return GatewayError(tr("Die Verbindung zum Agenten ist abgerissen."))


class _Body:
    """Was n8n schickt, mit Grenze in Bytes - Zeile fuer Zeile (Streaming) oder der Rest am Stueck."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.buffer = b""
        self.size = 0
        self.done = False

    def _more(self) -> bool:
        if self.done:
            return False
        try:
            chunk = next(self.chunks)
        except StopIteration:
            self.done = True
            return False
        except httpx.TimeoutException as error:
            raise too_slow() from error
        except httpx.HTTPError as error:
            log.warning("KI/n8n: Antwort abgerissen: %s", error.__class__.__name__)
            raise _broken() from error
        self.size += len(chunk)
        if self.size > MAX_BYTES:
            raise GatewayError(tr("Die Antwort des Agenten ist zu lang."))
        self.buffer += chunk
        return True

    def line(self) -> bytes | None:
        """Die naechste nicht leere Zeile - `None` am Ende."""
        while True:
            while b"\n" not in self.buffer:
                if not self._more():
                    rest, self.buffer = self.buffer, b""
                    return rest if rest.strip() else None
            line, self.buffer = self.buffer.split(b"\n", 1)
            if line.strip():
                return line

    def rest(self) -> bytes:
        while self._more():
            pass
        rest, self.buffer = self.buffer, b""
        return rest


def event_of(line: bytes | None, *, known: bool = False) -> dict | None:
    """
    Ein Ereignis des Streaming (ein Objekt mit `type`) - oder `None`. `known`: nur die vier, die
    n8n schickt - so erkennt die erste Zeile das Streaming; im Strom wird Unbekanntes uebersprungen.
    """
    try:
        data = json.loads(line.decode("utf-8")) if line else None
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("type"), str):
        return None
    return data if not known or data["type"] in EVENTS else None


def _node(event: dict) -> str:
    metadata = event.get("metadata")
    return str(metadata.get("nodeId") or "") if isinstance(metadata, dict) else ""


def _text(event: dict) -> str:
    content = event.get("content")
    return content if isinstance(content, str) else ""


def _failed(event: dict) -> GatewayError:
    # Der Text kommt aus n8n und dem Modell (etwa „model 'x' not found“) - nur der Knoten ins Protokoll.
    metadata = event.get("metadata") if isinstance(event.get("metadata"), dict) else {}
    log.warning("KI/n8n: Agent bricht ab in %s", str(metadata.get("nodeName") or "?")[:100])
    return GatewayError(tr("Der Agent hat abgebrochen."))


def _streamed(body: _Body, first: dict, chunks, ask) -> Pieces:
    """Bis zum ersten Stueck lesen (Fehler davor: kein Strom), dann Stueck fuer Stueck."""

    def events():
        yield first
        while (line := body.line()) is not None:
            event = event_of(line)
            if event is None:
                raise _unreadable()
            yield event

    found = events()
    node, opening = "", ""
    for event in found:
        if event["type"] == "error":
            raise _failed(event)
        if event["type"] == "item" and _text(event):
            node, opening = _node(event), _text(event)
            break
        if ask.seconds_left() <= 0:
            raise too_slow()
    else:
        raise _unreadable()  # zu Ende ohne ein einziges Stueck

    def pieces():
        try:
            yield opening
            for event in found:
                if _node(event) != node and event["type"] != "error":
                    continue  # ein anderer Knoten mit Streaming mischt sich nicht hinein
                if event["type"] == "item" and _text(event):
                    yield _text(event)
                elif event["type"] == "error":
                    raise _failed(event)
                elif event["type"] == "end":
                    return
            raise _broken()  # zu Ende ohne `end`
        finally:
            chunks.close()

    return Pieces(pieces(), chunks)


def parse(raw: bytes) -> tuple[str, int | None]:
    """`output` und, wenn da, die Token - sonst `GatewayError` ohne den Inhalt von n8n."""
    unreadable = _unreadable()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise unreadable from None
    if isinstance(data, list):
        if len(data) != 1:
            raise unreadable
        data = data[0]
    if not isinstance(data, dict) or not isinstance(data.get("output"), str) or not data["output"].strip():
        raise unreadable
    tokens = data.get("tokens")
    if tokens is None and isinstance(data.get("usage"), dict):
        tokens = data["usage"].get("total_tokens")
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
        tokens = None
    return data["output"], tokens


class _Done:
    def close(self) -> None:
        pass


def ask_agent(ask) -> Pieces:
    """
    Den Agenten fragen - sofort. Am Stueck: wartet, bis n8n geantwortet hat. Streaming: wartet bis
    zum ersten Stueck, der Rest kommt im Strom des Chats.
    """
    connection = _connection(ask.choice)
    if connection is None or not connection.url or not connection.secret:
        raise GatewayError(tr("Diesen Agenten gibt es nicht mehr."))
    seconds = ask.seconds_left()
    if seconds <= 0:
        raise too_slow()
    try:
        response, chunks = stream(
            "POST", connection.url, purpose=PURPOSE, timeout=httpx.Timeout(seconds, connect=5.0), chunk_size=None,
            headers={"Authorization": f"Bearer {connection.secret}", "Accept": "application/json"},
            json=payload(ask),
        )
    except OutboundError as error:
        log.warning("KI/n8n: Agent %s nicht erreichbar: %s", connection.pk, error)
        if isinstance(error.__cause__, httpx.TimeoutException):
            raise too_slow() from error
        raise GatewayError(tr("Der Agent ist nicht erreichbar.")) from error
    if response.status_code in (401, 403):
        chunks.close()
        raise GatewayError(tr("Der Agent lehnt den Zugang ab - das Token in der Verbindung prüfen."))
    if response.status_code >= 400:
        chunks.close()
        log.warning("KI/n8n: Agent %s antwortet %s", connection.pk, response.status_code)
        raise GatewayError(tr("Der Agent antwortet mit {status}.", status=response.status_code))
    body = _Body(chunks)
    try:
        line = body.line()
        first = event_of(line, known=True)
        if first is not None:
            return _streamed(body, first, chunks, ask)
        text, tokens = parse((line or b"") + b"\n" + body.rest())
    except BaseException:
        chunks.close()
        raise
    chunks.close()
    return Pieces((piece for piece in (text,)), _Done(), meta={"tokens": tokens} if tokens is not None else {})


# --- Verbindungsart ------------------------------------------------------------------------------


def clean(connection) -> None:
    """Gruppen geordnet speichern (`clean_groups`), die Beschreibung kurz."""
    options = dict(connection.options or {})
    options["groups"] = ", ".join(clean_groups([g for g in str(options.get("groups") or "").split(",")]))
    options["description"] = str(options.get("description") or "").strip()[:MAX_DESCRIPTION]
    connection.options = options


def test_connection(connection) -> dict:
    """
    Ohne Aufruf: jeder POST an den Webhook startet einen echten Lauf in n8n (Kosten, Ausfuehrungsdaten).
    Geprueft wird nur, was eingetragen ist - nie mit Adresse oder Token in der Meldung.
    """
    if not connection.url or not connection.secret:
        return {"ok": False, "detail": tr("Adresse und Token des Webhooks fehlen.")}
    return {"ok": True, "detail": tr("Eingetragen - n8n wird erst bei einer Frage im Chat angesprochen.")}


def in_use(connection) -> list[str]:
    from django.apps import apps

    conversations = apps.get_model("ki", "Conversation")
    return ["ki.n8n.connection.usedBy"] if conversations.objects.filter(model=f"{PREFIX}:{connection.pk}").exists() else []
