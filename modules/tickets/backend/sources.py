"""
Woher eine Aenderung kommt - fuer Erweiterungen, die Tickets aus einem anderen System einspielen.

Waehrend `importing("nextcloud_deck")` laeuft, tragen alle neuen Verlaufseintraege diese Herkunft
(`TicketEvent.source`). Die Erweiterung schickt danach nur zurueck, was ohne Herkunft entstand -
sonst ginge jede eingespielte Aenderung im Kreis.
"""

from contextlib import contextmanager
from contextvars import ContextVar

_source: ContextVar[str] = ContextVar("tickets_source", default="")
#: Entsteht der Eintrag gerade in einer Sitzung im Browser (nicht per Schluessel, MCP, Aufgabe)?
_session: ContextVar[bool] = ContextVar("tickets_session", default=False)


def current_source() -> str:
    return _source.get()


@contextmanager
def importing(source: str):
    token = _source.set(source)
    try:
        yield
    finally:
        _source.reset(token)


def written_in_session() -> bool:
    """
    Entsteht der Eintrag gerade in der Oberflaeche (Sitzung)? Fuer Erweiterungen, die nur dann etwas
    nach aussen schicken (eine Antwort per Mail) - per Schluessel oder MCP nie.
    """
    return _session.get()


@contextmanager
def from_request(request):
    """Waehrend des Schreibens: kam die Anfrage ueber die Sitzung (`via_session` des Core)?"""
    from core.backend.platform.access import via_session

    token = _session.set(via_session(request))
    try:
        yield
    finally:
        _session.reset(token)


@contextmanager
def in_session():
    """Fuer Tests und Wege, die selbst eine Sitzung pruefen: als entstuende der Eintrag in der Oberflaeche."""
    token = _session.set(True)
    try:
        yield
    finally:
        _session.reset(token)
