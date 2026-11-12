"""Wo die Erweiterung zuhoert: eine Organisation, ein Kontakt oder ein Eintrag der Chronik hat sich geaendert."""

from core.backend.registry.state import is_enabled

from .models import FrappeCrmSettings

MODULE = "crm.frappe_crm"


def on_record_changed(sender, kind, record_id, deleted, **kwargs):
    """Gleich in die Warteschlange - geschickt wird nach dem Speichern."""
    # Nur lesen: `load()` legte die Zeile an - schon das Speichern einer Organisation schriebe sonst hier.
    settings = FrappeCrmSettings.objects.filter(pk=1).first() if is_enabled(MODULE) else None
    if settings is None or not settings.ready:
        return
    from . import sync

    sync.enqueue(kind, record_id, deleted)
    if kind == "organization":
        # Ihr Deal (CRM 0.9: einer je Organisation) traegt Status, Ansprechpartner und zustaendig.
        sync.enqueue("deal", record_id, deleted, flush=False)


def connection_in_use(connection) -> list[str]:
    in_use = FrappeCrmSettings.objects.filter(connection_id=str(connection.id)).exists()
    return ["crm.frappe_crm.connection.usedBy"] if in_use else []
