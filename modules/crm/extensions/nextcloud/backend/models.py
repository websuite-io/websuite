"""
Der Nextcloud-Ordner einer Organisation - eine Zeile je Organisation, nicht in
`Organization.attributes`: so geht er mit der Erweiterung, und die Tabelle bleibt klein.

`connection_id` leer: die erste Verbindung der Art `nextcloud` (`folders.connection_for`) - die
meisten haben genau eine.
"""

import uuid

from django.conf import settings
from django.db import models


class OrganizationFolder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Wer ihn zuletzt eingetragen hat - bleibt leer, wenn das Konto geht.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    organization = models.OneToOneField("crm.Organization", on_delete=models.CASCADE, related_name="+")
    #: Pfad in den Dateien des Benutzers der Verbindung: `/Kunden/Bäckerei Sonnenschein` (`folders.clean_path`).
    path = models.CharField(max_length=500)
    connection_id = models.CharField(max_length=36, blank=True, default="")

    class Meta:
        ordering = ("path",)


class FolderSettings(models.Model):
    """
    Einstellungen der Erweiterung (eine Zeile, nur Administratoren): `root` - der Wurzelordner, unter
    dem jeder gesetzte Ordner liegen muss (`/Kunden`). Leer: keine Einschraenkung.
    """

    root = models.CharField(max_length=500, blank=True, default="")

    @classmethod
    def load(cls) -> "FolderSettings":
        return cls.objects.get_or_create(pk=1)[0]
