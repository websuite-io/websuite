"""
Daten exportieren - ein Recht des Core (`core.export`), geprueft an einer Stelle.

**Was das Recht sperrt und was nicht.** Am Server sperrt es, was ein Konto sonst nicht hat: die
Sicherung des Kontos, Dateien, die der Server erzeugt (`require_export`), und Zugaenge fuer
Programme (API-Schluessel, MCP). Exporte, die der Browser selbst aus Daten baut, die das Konto
ohnehin lesen darf (CSV einer Liste, Kopieren einer Tabelle), blendet es nur aus - das ist keine
Grenze fuer Daten: wer etwas lesen darf, kann es auch mitnehmen (Bildschirm, Entwicklerwerkzeuge,
`/api/db` mit der Sitzung). Wer etwas nicht mitnehmen soll, darf es nicht lesen. Vergeben wird es
wie jedes Recht unter Einstellungen → Gruppen, je Gruppe und je Konto (`registry/rights.py`);
Administratoren haben es immer.

    from core.backend.platform.exports import log_export, require_export

    require_export(request)                     # 403 ohne Recht
    log_export(request.user, "scripts.docx", rows=12)

Einzelne Dateien bei der Arbeit (Anhang eines Tickets, eine Rechnung als PDF, ein Profilbild)
brauchen es nicht. Welche Endpunkte Dateien ausliefern, prueft der Sicherheitsvertrag
(`test_security_contract.py`, `DOWNLOADS`): jeder nutzt `require_export` oder steht mit Grund
in der Liste.

Jeder Export steht im Ereignisspeicher (`core.export`): wer, welche Art, welche Tabellen mit wie
vielen Zeilen - nie Inhalte.
"""

from __future__ import annotations

from ninja.errors import HttpError

from core.backend.i18n import tr

#: Das Recht - angemeldet in `platform/apps.py`, Beschriftung `core.rights.export`.
EXPORT_RIGHT = "core.export"


def can_export(user) -> bool:
    """Darf dieses Konto Daten exportieren? Administratoren immer, sonst mit dem Recht."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return False
    if getattr(user, "is_staff", False):
        return True
    from core.backend.registry.rights import has_right

    return has_right(user, EXPORT_RIGHT)


def require_export(request) -> None:
    """Ohne das Recht `core.export`: 403 - von jedem Weg aus gleich."""
    if not can_export(request.user):
        raise HttpError(403, tr("Daten exportieren darf nur, wer das Recht dazu hat - ein Administrator vergibt es unter Einstellungen → Organisation → Gruppen und Rechte."))


def log_export(user, kind: str, *, tables: dict | None = None, rows: int | None = None, **details) -> None:
    """
    Einen Export in den Ereignisspeicher schreiben (`core.export`) - wirft nie.

    `kind` sagt, was exportiert wurde (`account.zip`, `api_key`, `mcp` …), `tables` je Tabelle die
    Zahl der Zeilen. Nur Zahlen und Namen, keine Inhalte.
    """
    from . import event_log

    properties: dict = {"kind": str(kind)[:80]}
    if tables is not None:
        properties["tables"] = {str(name): int(count) for name, count in tables.items()}
        properties["rows"] = sum(properties["tables"].values())
    if rows is not None:
        properties["rows"] = int(rows)
    properties.update({key: value for key, value in details.items() if isinstance(value, (str, int, bool))})
    event_log.record("core.export", source="core", subject_type="core.export", subject_id=kind,
                     actor=user, properties=properties)


def grant_export(username: str) -> None:
    """Einem Konto das Recht geben, zu den Rechten, die es schon hat - fuer Einrichtung und Tests."""
    from django.conf import settings

    from core.backend.registry.rights import read_rights, with_entry, write_rights

    stored = read_rights(settings.DATA_DIR)
    names = {*stored["users"].get(username, ()), EXPORT_RIGHT}
    write_rights(settings.DATA_DIR, with_entry(stored, "users", username, names))
