"""
Dokumente im Portal (Kunden-Portal 1.0): eine Zeile je Datei, die Datei selbst unter `MEDIA_ROOT`
(`kundenportal-dokumente/<organisation>/<zufall>-<name><sichere endung>`).

Gebunden an Organisation **und** Unternehmen (Core 1.3.5): ein Zugang sieht nur die Dokumente seines
Unternehmens. `project_id` begrenzt ein Dokument auf Zugänge, die dieses Projekt sehen; `admins_only`
auf Portal-Admins (etwa Verträge). Ohne beides sieht es jeder Zugang der Organisation.
"""

import os
import re
import uuid

from django.conf import settings
from django.db import models

#: Endungen, die auf der Platte bleiben dürfen - alles andere wird `.bin` (wie bei den Anhängen der Tickets).
SAFE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".txt", ".csv", ".docx", ".xlsx", ".pptx",
                   ".odt", ".ods", ".odp", ".zip", ".mp4", ".mp3"}


def document_path(instance, filename: str) -> str:
    base, ext = os.path.splitext(os.path.basename(filename or "datei"))
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-")[:80] or "datei"
    ext = ext.lower() if ext.lower() in SAFE_EXTENSIONS else ".bin"
    organization = re.sub(r"[^A-Za-z0-9-]+", "", str(instance.organization_id))[:64] or "ohne"
    return f"kundenportal-dokumente/{organization}/{uuid.uuid4().hex[:12]}-{safe}{ext}"


class PortalDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization_id = models.CharField(max_length=64, db_index=True)
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="+")
    title = models.CharField(max_length=200)
    #: Der Name, unter dem man die Datei sieht und herunterlädt.
    name = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField(default=0)
    #: Am Inhalt erkannt - Bilder und PDF zeigt der Browser, alles andere ist ein Download.
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    file = models.FileField(upload_to=document_path, max_length=300)
    project_id = models.CharField(max_length=64, blank=True, default="")
    admins_only = models.BooleanField(default=False)
    #: Vom Kunden hochgeladen - er (und nur er) darf es wieder löschen.
    from_customer = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class DocumentSettings(models.Model):
    """
    Je Unternehmen: dürfen Kunden selbst Dateien hochladen? Vorgabe: nein. Und: zeigt das Portal den
    Nextcloud-Ordner der Organisation (`nextcloud.py`) - welchen Unterordner, wohin Uploads der Kunden gehen.
    """

    company = models.OneToOneField("core.Company", on_delete=models.CASCADE, related_name="+")
    customer_upload = models.BooleanField(default=False)
    nextcloud = models.BooleanField(default=False)
    #: Unterordner des Kundenordners, relativ und gesäubert (`outbound.webdav.clean_folder`), nie leer.
    nextcloud_folder = models.CharField(max_length=100, default="Freigegeben")
    nextcloud_upload_folder = models.CharField(max_length=100, default="Vom Kunden")

    @classmethod
    def load(cls, company) -> "DocumentSettings":
        return cls.objects.get_or_create(company=company)[0]
