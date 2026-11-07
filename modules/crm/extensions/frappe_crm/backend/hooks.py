"""Wo die Erweiterung zuhoert: eine Organisation, ein Kontakt oder ein Eintrag der Chronik hat sich geaendert."""

from core.backend.registry.state import is_enabled

from .models import FrappeCrmSettings

MODULE = "crm.frappe_crm"


def on_record_changed(sender, kind, record_id, deleted, **kwargs):
    """Gleich in die Warteschlange - geschickt wird nach dem Speichern."""
    if not is_enabled(MODULE) or not FrappeCrmSettings.load().ready:
        return
    from . import sync

    sync.enqueue(kind, record_id, deleted)
    if kind == "organization":
        # Ihr Deal (CRM 0.9: einer je Organisation) traegt Status, Ansprechpartner und zustaendig.
        sync.enqueue("deal", record_id, deleted, flush=False)


def connection_in_use(connection) -> list[str]:
    in_use = FrappeCrmSettings.objects.filter(connection_id=str(connection.id)).exists()
    return ["crm.frappe_crm.connection.usedBy"] if in_use else []
