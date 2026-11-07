"""
Was der Nextcloud-Ordner zur Sicherung beitraegt: je Organisation ihr Pfad.

Exportiert wird alles (die Ordner gehoeren dem Team, wie das CRM). Eingelesen wird nur, was fehlt:
eine Organisation, die schon einen Ordner hat, behaelt ihn; eine, die es nicht gibt, faellt weg;
ein Pfad wird gesaeubert wie beim Eintragen (`folders.clean_path`) - was dort abgelehnt wuerde,
faellt ebenso weg, und ein Pfad ausserhalb des Wurzelordners (`folders.inside_root`) auch. „Alles ersetzen“ loescht nichts. Die Tabelle ist nur lesbar - ohne Adminrecht
spielt der Core sie gar nicht erst ein (`platform/backup.restorable`).
"""

from django.contrib.auth import get_user_model

from core.backend.platform.backup import as_int, as_uuid

from .folders import PathError, clean_path, inside_root, root
from .models import OrganizationFolder


class NextcloudFolderBackup:
    module = "crm.nextcloud"
    #: Nach dem CRM (Organisationen), vor den Tickets.
    order = 35

    def tables(self):
        return ("crm_nextcloud_folders",)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        Organization = OrganizationFolder._meta.get_field("organization").related_model
        organizations = set(Organization.objects.values_list("pk", flat=True))
        taken = set(OrganizationFolder.objects.values_list("organization_id", flat=True))
        users = set(get_user_model().objects.values_list("pk", flat=True))
        base = root()
        written = 0
        for row in data.get("crm_nextcloud_folders") or []:
            if not isinstance(row, dict):
                continue
            organization = as_uuid(row.get("organization_id"))
            if organization not in organizations or organization in taken:
                continue
            try:
                path = clean_path(str(row.get("path") or ""))
            except PathError:
                continue
            if not path or not inside_root(path, base):
                continue
            author = as_int(row.get("user_id"), None)
            OrganizationFolder.objects.create(
                organization_id=organization, path=path, connection_id=str(row.get("connection_id") or "")[:36],
                user_id=author if author in users else None,
            )
            taken.add(organization)
            written += 1
        return {"crm_nextcloud_folders": written}
