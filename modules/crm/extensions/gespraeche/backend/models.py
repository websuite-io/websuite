"""
Gespraeche an einer Organisation - Opening, Setting, Closing, Kundenmeeting oder was ein Admin als
Art anlegt - mit Notizen, Teilnehmern und Dateien (Transkripte, Aufnahmen). Eine Erweiterung des CRM
(`crm.gespraeche`), die Tabellen tragen ihr Label `crm_gespraeche`.

- **Je Unternehmen** wie die Chronik (`CompanyOwned`): ein Gespraech gehoert dem Unternehmen, in dem
  es an der Organisation geschrieben wurde (`crm/public.state_company`); bei getrennter Kundenkartei
  immer dem der Organisation.
- **Kontakte und Teilnehmer** als Listen von Kennungen (JSON), nicht als Verknuepfungstabellen: so
  bleiben Sicherung und `/api/db` eine Tabelle. Wer nicht mehr da ist, faellt beim Lesen weg.
- **Die Chronik** bekommt je Gespraech einen Eintrag (`activity`, eine Notiz des CRM); er geht mit.
- **Dateien** liegen lokal im Medienspeicher (`file`) oder im Kundenordner in Nextcloud
  (`nextcloud_path`); der ausgelesene Text eines Transkripts steht in `text` und ist durchsuchbar.
"""

import uuid

from django.conf import settings
from django.db import models

from core.backend.database.models import CompanyOwned


class Conversation(CompanyOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Wer es angelegt hat - bleibt leer, wenn das Konto geht.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    organization = models.ForeignKey("crm.Organization", on_delete=models.CASCADE, related_name="+")
    #: Schluessel der Art aus den Einstellungen (`opening` …) - und ihr Name beim Speichern, der stehen
    #: bleibt, wenn die Art spaeter umbenannt oder entfernt wird.
    kind = models.CharField(max_length=40)
    kind_label = models.CharField(max_length=80, blank=True, default="")
    occurred_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    location = models.CharField(max_length=200, blank=True, default="")
    #: Ein Link zum Termin (Videokonferenz) - nur http(s), geprueft beim Speichern, im Browser `safeHref`.
    link = models.CharField(max_length=500, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    outcome = models.CharField(max_length=500, blank=True, default="")
    next_step = models.CharField(max_length=500, blank=True, default="")
    #: Kontakte dieser Organisation (UUIDs als Text) und Teilnehmer aus dem Team (Konto-ids).
    contact_ids = models.JSONField(default=list, blank=True)
    participant_ids = models.JSONField(default=list, blank=True)
    #: Der Eintrag in der Chronik des CRM - geschrieben beim Anlegen, nachgefuehrt beim Aendern.
    activity = models.ForeignKey("crm.Activity", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ("-occurred_at",)
        indexes = [models.Index(fields=["organization", "-occurred_at"], name="crm_gespr_org_time")]

    def __str__(self):
        return f"{self.kind_label or self.kind} {self.occurred_at:%Y-%m-%d}"


class ConversationFile(CompanyOwned):
    TRANSCRIPT, VIDEO, AUDIO = "transcript", "video", "audio"
    KINDS = [(TRANSCRIPT, "Transkript"), (VIDEO, "Video"), (AUDIO, "Audio")]
    LOCAL, NEXTCLOUD = "local", "nextcloud"
    STORAGES = [(LOCAL, "lokal"), (NEXTCLOUD, "Nextcloud")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="files")
    #: Der gesaeuberte Name, wie er hochgeladen wurde.
    name = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField(default=0)
    #: Am Inhalt erkannt (`files.detect`), nie aus Name oder Angabe des Browsers.
    content_type = models.CharField(max_length=100)
    kind = models.CharField(max_length=20, choices=KINDS)
    storage = models.CharField(max_length=20, choices=STORAGES, default=LOCAL)
    file = models.FileField(upload_to="crm_gespraeche/%Y/%m/", blank=True, max_length=300)
    #: In Nextcloud: die Verbindung, der Pfad in den Dateien ihres Benutzers und wo die Datei aufgeht.
    nextcloud_connection_id = models.CharField(max_length=36, blank=True, default="")
    nextcloud_path = models.CharField(max_length=800, blank=True, default="")
    nextcloud_url = models.CharField(max_length=800, blank=True, default="")
    #: Der Text eines Transkripts - ohne Zeitstempel (vtt, srt), aus docx die Absaetze; leer bei pdf.
    text = models.TextField(blank=True, default="")

    class Meta:
        ordering = ("created_at",)

    def save(self, *args, **kwargs):
        # Eine Datei gehoert dem Unternehmen ihres Gespraechs.
        self.company_id = self.conversation.company_id
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ConversationTemplate(models.Model):
    """
    Eine Vorlage fuer die Notizen - Gliederung, Leitfragen, Checkliste - mit Platzhaltern
    (`templates.render`). Je Art eine oder mehrere, eine davon die Voreinstellung. `company` leer:
    fuer alle Unternehmen (aendern nur, wer zu allen gehoert, `companies.settings_company`); sonst nur
    fuer dieses. `for_all` spiegelt das fuer die Sicherung (dort setzt der Core jeder Zeile ein
    Unternehmen).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    company = models.ForeignKey("core.Company", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    for_all = models.BooleanField(default=True)
    #: Schluessel der Art; leer: fuer jede Art.
    kind = models.CharField(max_length=40, blank=True, default="")
    name = models.CharField(max_length=120)
    body = models.TextField(blank=True, default="")
    position = models.PositiveIntegerField(default=0)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ("kind", "position", "name")

    def save(self, *args, **kwargs):
        self.for_all = self.company_id is None
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ConversationSettings(models.Model):
    """
    Was fuer das ganze Team gilt (eine Zeile, nur Administratoren): die Arten, wo Dateien liegen und
    wie gross eine sein darf. Leer gelesen gelten die Voreinstellungen (`settings.py` der Erweiterung).
    """

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    #: `[{"key", "label", "enabled", "tone", "suggest_status"}]` in der Reihenfolge der Auswahl.
    kinds = models.JSONField(default=list, blank=True)
    #: `nextcloud`: in den Kundenordner, wenn die Organisation einen hat; `local`: immer auf den Server.
    storage = models.CharField(max_length=20, default="nextcloud")
    max_mb = models.PositiveIntegerField(default=500)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls) -> "ConversationSettings":
        return cls.objects.get_or_create(pk=1)[0]
