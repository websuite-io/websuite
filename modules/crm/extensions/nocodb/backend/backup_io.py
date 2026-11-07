"""
Was der NocoDB-Spiegel zur Sicherung beitraegt: gespiegelte Tabellen, ihre Datensaetze und welche
Datensaetze zu welcher Organisation gehoeren (`crm_external_tables`, `crm_external_records`,
`crm_external_links`).

Gepflegt werden die Zeilen vom Abgleich; die Sicherung haelt fest, was das Team zuletzt sah - auch
wenn NocoDB weg ist. Der naechste Abgleich gleicht sie wieder an NocoDB an (und entfernt, was dort
nicht mehr steht). Die Zugangsdaten zu NocoDB stehen in der Verbindung des Core und kommen nie mit.

- **Export:** alles - der Spiegel gehoert dem Team, wie das CRM.
- **Einlesen** nur, was fehlt: eine Tabelle, deren Kennung oder Name es gibt, bleibt; ein Datensatz,
  dessen Kennung oder Paar (Tabelle, NocoDB-Id) es gibt, ebenso; eine Zuordnung nur zu einem Datensatz
  und einer Organisation, die es gibt, und nur einmal je Paar. Ein Kontakt, der nicht zur Organisation
  gehoert, faellt weg (die Zuordnung bleibt). Die Tabellen sind nur lesbar - ohne Adminrecht spielt der
  Core sie gar nicht erst ein (`platform/backup.restorable`). „Alles ersetzen“ loescht nichts.
"""

from django.contrib.auth import get_user_model

from core.backend.platform.backup import as_int, as_time, as_uuid
from modules.crm.public import Contact, Organization

from .models import ExternalLink, ExternalRecord, ExternalTable


def _text(value, limit: int) -> str:
    return str(value or "")[:limit]


class NocoDBMirrorBackup:
    module = "crm.nocodb"
    #: Nach dem CRM (Organisationen, Kontakte), vor dem Nextcloud-Ordner.
    order = 32

    def tables(self):
        return ("crm_external_tables", "crm_external_records", "crm_external_links")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        users = set(get_user_model().objects.values_list("pk", flat=True))

        def common(row) -> dict:
            author = as_int(row.get("user_id"), None)
            return {"user_id": author if author in users else None,
                    "external_id": _text(row.get("external_id"), 255), "synced_at": as_time(row.get("synced_at"))}

        written = {"NocoDB-Tabellen": 0, "NocoDB-Datensätze": 0, "NocoDB-Zuordnungen": 0}

        known_tables = set(ExternalTable.objects.values_list("pk", flat=True))
        table_names = set(ExternalTable.objects.values_list("name", flat=True))
        for row in data.get("crm_external_tables") or []:
            if not isinstance(row, dict):
                continue
            pk, name = as_uuid(row.get("id")), _text(row.get("name"), 100).strip()
            if pk is None or pk in known_tables or not name or name in table_names:
                continue
            columns = row.get("columns")
            ExternalTable.objects.create(
                id=pk, name=name, label=_text(row.get("label"), 100), in_sidebar=row.get("in_sidebar") is not False,
                columns=[c for c in columns if isinstance(c, dict)] if isinstance(columns, list) else [],
                rows=max(0, as_int(row.get("rows"), 0)), position=max(0, as_int(row.get("position"), 0)), **common(row),
            )
            known_tables.add(pk)
            table_names.add(name)
            written["NocoDB-Tabellen"] += 1

        known_records = set(ExternalRecord.objects.values_list("pk", flat=True))
        pairs = set(ExternalRecord.objects.values_list("table", "external_id"))
        new = []
        for row in data.get("crm_external_records") or []:
            if not isinstance(row, dict):
                continue
            pk, table = as_uuid(row.get("id")), _text(row.get("table"), 100).strip()
            fields = common(row)
            if pk is None or pk in known_records or not table or (table, fields["external_id"]) in pairs:
                continue
            new.append(ExternalRecord(id=pk, table=table, title=_text(row.get("title"), 300),
                                      data=row.get("data") if isinstance(row.get("data"), dict) else {}, **fields))
            known_records.add(pk)
            pairs.add((table, fields["external_id"]))
        ExternalRecord.objects.bulk_create(new, batch_size=500)
        written["NocoDB-Datensätze"] = len(new)

        organizations = set(Organization.objects.values_list("pk", flat=True))
        contacts = dict(Contact.objects.values_list("pk", "organization_id"))
        known_links = set(ExternalLink.objects.values_list("pk", flat=True))
        linked = set(ExternalLink.objects.values_list("record_id", "organization_id"))
        new = []
        for row in data.get("crm_external_links") or []:
            if not isinstance(row, dict):
                continue
            pk, record, organization = as_uuid(row.get("id")), as_uuid(row.get("record_id")), as_uuid(row.get("organization_id"))
            if pk is None or pk in known_links or record not in known_records or organization not in organizations \
                    or (record, organization) in linked:
                continue
            contact = as_uuid(row.get("contact_id"))
            new.append(ExternalLink(id=pk, record_id=record, organization_id=organization,
                                    contact_id=contact if contact is not None and contacts.get(contact) == organization else None,
                                    **common(row)))
            known_links.add(pk)
            linked.add((record, organization))
        ExternalLink.objects.bulk_create(new, batch_size=500)
        written["NocoDB-Zuordnungen"] = len(new)
        return written
