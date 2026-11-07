"""
Antworten der KI fuer andere Module - ueber `modules/ki/public/` (KI 0.3).

Eine Erweiterung eines anderen Moduls (etwa `kundenportal.ki`) baut ihre Nachrichten selbst und
bekommt hier die Antwort: als Strom im Format des AI SDK (`stream_answer`, fuer eine Seite) oder
als fertigen Text (`complete`, fuer eine Aufgabe im Hintergrund). Rechte, Bremse und Kontext prueft
die Erweiterung vorher - hier steht nur, was bei jeder Antwort gleich ist: Anbieter und Modell
(`providers.py`), die Zahl paralleler Antworten je Konto, die Laenge, der Umgang mit Fehlern des
Dienstes (nie Adresse oder Schluessel, `gateway.py`) - und die Grenzen der KI (KI 1.0, `limits.py`):
Laufzeit je Antwort, Anfragen und Token je Konto und Tag (`user=None`: gezaehlt fuer den Server).
"""

import uuid

from django.utils import translation
from ninja.errors import HttpError

from core.backend.i18n import tr

from . import limits, ui_stream
from .api import _begin, _daily, _end, _gateway_error, _model, _streaming
from .gateway import GatewayError, stream_chat, too_slow
from .providers import access_for


def ai_ready(user) -> bool:
    """Gibt es fuer dieses Konto (oder `None`: fuer den Server) einen Anbieter?"""
    return access_for(user) is not None


def _access(user):
    access = access_for(user)
    if access is None:
        raise HttpError(409, tr("Die KI ist noch nicht eingerichtet."))
    return access


def stream_answer(user, messages: list[dict], *, max_chars: int, on_done=None, server: bool = False):
    """
    Die Antwort auf `messages` (`[{role, content}]`) als Strom fuer den Browser. Wirft `HttpError`
    (409 ohne Anbieter, 424/429 vom Dienst), bevor der Strom beginnt. `on_done(text)` laeuft, wenn
    der Strom endet - auch abgebrochen, mit dem bis dahin Gesagten.

    `server=True`: der Anbieter des Servers (die Verbindung der Art `ki`), nicht der des Kontos -
    fuer Konten ohne eigenen Zugang zur KI, etwa Kunden im Portal. `user` zaehlt dann nur fuer die
    Zahl paralleler Antworten.
    """
    access = _access(None if server else user)
    _daily(user)
    _begin(user)
    deadline = limits.deadline()
    try:
        model = _model(access)
        pieces = stream_chat(access, model, messages, deadline=deadline)
    except GatewayError as error:
        _end(user)
        raise _gateway_error(error) from error
    except BaseException:
        _end(user)
        raise

    answer_id = str(uuid.uuid4())
    language = translation.get_language()
    finished = False

    def cleanup():
        nonlocal finished
        if finished:
            return
        finished = True
        try:
            pieces.close()
            limits.add_tokens(user, pieces.tokens)
        finally:
            _end(user)

    def events():
        part = f"text-{answer_id}"
        received: list[str] = []
        with translation.override(language):
            try:
                yield ui_stream.start(answer_id)
                yield ui_stream.text_start(part)
                for piece in pieces:
                    received.append(piece)
                    yield ui_stream.text_delta(part, piece)
                    if sum(len(p) for p in received) > max_chars:
                        raise GatewayError(tr("Die Antwort wurde zu lang und ist hier abgeschnitten."))
                    if limits.past(deadline):
                        raise too_slow()
                yield ui_stream.text_end(part)
                yield ui_stream.finish()
            except GatewayError as error:
                yield ui_stream.text_end(part)
                yield ui_stream.error(str(error))
            finally:
                cleanup()
                if on_done is not None:
                    on_done("".join(received))
            yield ui_stream.done()

    response = _streaming(events())
    response._resource_closers.append(cleanup)
    return response


def complete(user, messages: list[dict], *, max_chars: int) -> str:
    """
    Die ganze Antwort als Text - fuer Aufgaben im Hintergrund (`user=None`: der Anbieter des
    Servers, also die Verbindung der Art `ki`). Wirft `GatewayError` ohne Anbieter oder wenn der
    Dienst nicht will; zu Langes wird abgeschnitten.
    """
    access = access_for(user)
    if access is None:
        raise GatewayError(tr("Die KI ist noch nicht eingerichtet."), 409)
    try:
        model = _model(access)
    except HttpError as error:
        raise GatewayError(str(error.message if hasattr(error, "message") else error)) from error
    if not limits.take(user):
        raise GatewayError(tr("Deine Grenze für die KI ist für heute erreicht - morgen geht es weiter."), 429)
    deadline = limits.deadline()
    pieces = stream_chat(access, model, messages, deadline=deadline)
    received: list[str] = []
    size = 0
    try:
        for piece in pieces:
            received.append(piece)
            size += len(piece)
            if size > max_chars or limits.past(deadline):
                break
    finally:
        pieces.close()
        limits.add_tokens(user, pieces.tokens)
    return "".join(received)[:max_chars]
