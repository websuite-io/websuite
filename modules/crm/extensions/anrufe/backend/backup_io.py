"""
Was die Anrufe zur Sicherung beitragen: die Anrufarten (`crm_call_types`) mit ihrem Status je Ergebnis.

- **Export:** alle Anrufarten - sie gelten fuers Team, jedes Konto mit dem CRM liest sie.
- **Einlesen** nur, was fehlt: eine Art, deren Kennung **oder** Name es schon gibt, bleibt, wie sie ist
  (eine frische Installation hat die drei Arten der Vorgabe mit eigenen Kennungen - ohne den Namen
  stuende „Kaltakquise“ danach zweimal da). Der Status je Ergebnis wird geprueft wie in den
  Einstellungen (`api.checked_outcome_status`); ein unbekannter Status faellt weg, nicht die Art.
  Die Tabelle ist nur lesbar - ohne Adminrecht spielt der Core sie gar nicht erst ein
  (`platform/backup.restorable`). „Alles ersetzen“ loescht nichts.

Die Chronik nennt die Art eines Anrufs mit Namen (`call_type_name`); der Verweis selbst bleibt beim
Einlesen leer, wie bisher.
"""

from ninja.errors import HttpError

from core.backend.platform.backup import as_int, as_uuid
from modules.crm.public import ORGANIZATION_STATUSES, CallType


def _outcome_status(value) -> dict:
    """Wie `api.checked_outcome_status`, nur ohne 400: was nicht passt, faellt einzeln weg."""
    from .api import checked_outcome_status

    if not isinstance(value, dict):
        return {}
    statuses = dict(ORGANIZATION_STATUSES)
    try:
        return checked_outcome_status({str(k)[:60]: v for k, v in value.items() if isinstance(v, str) and v in statuses})
    except HttpError:
        return {}


class CallTypeBackup:
    module = "crm.anrufe"
    #: Nach dem CRM (30), vor dem Nextcloud-Ordner.
    order = 31

    def tables(self):
        return ("crm_call_types",)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        known = set(CallType.objects.values_list("pk", flat=True))
        names = {name.strip().casefold() for name in CallType.objects.values_list("name", flat=True)}
        written = 0
        for row in data.get("crm_call_types") or []:
            if not isinstance(row, dict):
                continue
            pk = as_uuid(row.get("id"))
            name = str(row.get("name") or "").strip()[:100]
            if pk is None or pk in known or not name or name.casefold() in names:
                continue
            CallType.objects.create(
                id=pk, name=name, position=max(0, as_int(row.get("position"), 0)),
                outcome_status=_outcome_status(row.get("outcome_status")),
            )
            known.add(pk)
            names.add(name.casefold())
            written += 1
        return {"Anrufarten": written}
