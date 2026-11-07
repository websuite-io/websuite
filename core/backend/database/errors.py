"""
Fehler, die eine Regel des Datenmodells meldet - mit einem Satz fuer Menschen.

`DataRuleError` ist ein `IntegrityError`: Aufrufer, die das abfangen (Import, MCP), bleiben
unveraendert. Die API zeigt ihre Meldung, weil sie aus unserem Code stammt. Andere
`IntegrityError` kommen von der Datenbank und verraten Tabellen, Spalten oder ob eine fremde id
existiert - deren Text geht nie nach aussen (Sicherheits-Review 21.10.2026).
"""

import logging

from django.db import IntegrityError

log = logging.getLogger(__name__)


class DataRuleError(IntegrityError):
    """Eine verletzte Regel des Modells (Telefonnummer, Zuordnung …) - die Meldung ist fuer Menschen."""


def integrity_message(exc: IntegrityError) -> str:
    """
    Was von einem `IntegrityError` nach aussen geht - fuer jeden Weg gleich (`/api/db`, MCP, …):
    der Satz einer `DataRuleError`, sonst eine feste Meldung. Der Text der Datenbank steht nur im
    Protokoll.
    """
    from core.backend.i18n import tr

    if isinstance(exc, DataRuleError):
        return str(exc)
    log.warning("IntegrityError: %s", exc)
    return tr("Die Daten passen nicht zum Datenmodell (doppelt oder Verweis fehlt).")
