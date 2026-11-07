"""
Wer gerade schreibt - fuer Code, der keinen Request in der Hand hat.

Ein Modul, das bei einer Aenderung selbst etwas festhaelt (das CRM schreibt
jede Statusaenderung in die Chronik), tut das in einem Signal. Dort gibt es nur
die Zeile, nicht den Menschen. Bei gemeinsamen Tabellen ist `row.user` aber der,
der die Zeile **angelegt** hat, nicht der, der sie gerade aendert.

`/api/db` setzt den Akteur fuer die Dauer eines Schreibvorgangs; ein
Verwaltungsbefehl kann es mit `acting_as(user)` selbst tun. Ausserhalb davon
ist er `None`, und der Aufrufer faellt auf etwas Sinnvolles zurueck.
"""

from contextlib import contextmanager
from contextvars import ContextVar

_actor: ContextVar = ContextVar("modulstack_actor", default=None)
#: Auf welchem Weg geschrieben wird (Core 1.3.8, Verlauf je Feld): `mcp`, `import`, `automation`,
#: `restore` ... - ohne Angabe entscheidet `database/history.py` nach der Anfrage (Oberflaeche/API).
_via: ContextVar = ContextVar("modulstack_via", default=None)


def current_actor():
    """Das Konto, das gerade schreibt - oder `None`."""
    return _actor.get()


def current_via() -> str | None:
    """Der Weg, auf dem gerade geschrieben wird - oder `None` (dann gilt die Anfrage)."""
    return _via.get()


@contextmanager
def acting_as(user, *, via: str | None = None):
    """`via`: der Weg fuer den Verlauf (`"mcp"`, `"automation"` ...); ohne bleibt der aeussere."""
    token = _actor.set(user)
    via_token = _via.set(via) if via else None
    try:
        yield user
    finally:
        if via_token is not None:
            _via.reset(via_token)
        _actor.reset(token)


@contextmanager
def writing_via(via: str):
    """Nur den Weg setzen (Import, Sicherung) - der Akteur bleibt, wer er ist."""
    token = _via.set(via)
    try:
        yield
    finally:
        _via.reset(token)
