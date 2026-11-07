"""
Die Daten von Mail (0.1).

- **Postfach** (`Mailbox`): welche Verbindung der Art `mail` (Core, Einstellungen → Verbindungen)
  abgerufen wird, wem es gehoert (ein Unternehmen oder alle, `all_companies`) und welche Gruppen es
  lesen. Die Zugangsdaten liegen nur in der Verbindung.
- **Mail** (`Message`): eine abgeholte (`in`) oder gesendete (`out`) Nachricht - Kopf, Text, Thread.
  HTML wird beim Abholen zu Text und, bereinigt, fuer die HTML-Ansicht gespeichert (0.2). Die Mails
  bleiben auf dem Server, hier liegt ein Zwischenstand.
- **Anhang** (`Attachment`): Datei einer Mail, Typ am Inhalt erkannt, nie als Seite ausgeliefert.
- **Zuordnung** (`Link`): eine Mail haengt an einem Ziel, das eine Erweiterung anbietet (etwa
  `crm.organization`) - automatisch oder von Hand.

Keine Tabelle steht in `/api/db`: Mails lesen geht nur ueber `/api/mail` mit dem Recht `mail.read`
und den Gruppen des Postfachs (`access.py`).
"""

import os
import re
import uuid

from django.conf import settings
from django.db import models

from core.backend.database.models import CompanyOwned

#: Endungen, die eine gespeicherte Datei behalten darf - alles andere wird `.bin`.
SAFE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".csv", ".docx", ".xlsx",
                   ".pptx", ".odt", ".ods", ".zip", ".ics", ".vcf", ".eml"}


#: Vorgabe fuer `Mailbox.max_bytes_per_day`: 500 MB.
DEFAULT_BYTES_PER_DAY = 500 * 1024 * 1024


class Mailbox(CompanyOwned):
    #: Wie weit Erweiterungen dem Absender trauen (`trusted`): `auto` - setzt der Mailserver
    #: `Authentication-Results`, nur bestandene; `require` - nur bestandene, ohne Angabe keine; `off` - jedem.
    AUTO, REQUIRE, OFF = "auto", "require", "off"
    CHECKS = ((AUTO, "wenn der Server prueft"), (REQUIRE, "immer"), (OFF, "aus"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=100)
    #: Kennung der Verbindung (`core.Connection`, Art `mail`) - nur die Kennung, nie der Zugang.
    connection_id = models.CharField(max_length=36)
    #: Gehoert allen Unternehmen statt nur `company`.
    all_companies = models.BooleanField(default=False)
    #: Gruppen, die es lesen (mit dem Recht `mail.read`); `*` alle, leer nur Administratoren.
    groups = models.JSONField(default=list, blank=True)
    folder = models.CharField(max_length=200, default="INBOX")
    #: Abgeholte Mails am Server als gelesen markieren (sonst nur lesen, `BODY.PEEK`).
    mark_seen = models.BooleanField(default=False)
    #: „Nur geprüfte Absender zuordnen“ - siehe `CHECKS`.
    sender_check = models.CharField(max_length=8, choices=CHECKS, default=AUTO)
    #: Kennung des eigenen Mailservers in `Authentication-Results` (authserv-id, etwa `mx.firma.de`; mehrere
    #: durch Komma). Gesetzt zaehlen nur Kopfzeilen mit dieser Kennung - und *Wenn der Server prueft* wird
    #: zu *Immer* (der Server prueft ja). Leer: die oberste Kopfzeile zaehlt (0.1).
    authserv_id = models.CharField(max_length=200, blank=True, default="")
    #: Hoechstens so viele Bytes holt der Abruf je Tag (seit Mitternacht) - der Rest bleibt am Server und kommt
    #: am naechsten Tag (`store.fetch_mailbox`).
    max_bytes_per_day = models.BigIntegerField(default=DEFAULT_BYTES_PER_DAY)
    active = models.BooleanField(default=True)
    uidvalidity = models.BigIntegerField(null=True, blank=True)
    last_uid = models.BigIntegerField(default=0)
    last_fetch_at = models.DateTimeField(null=True, blank=True)
    last_fetch_ok = models.BooleanField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")
    #: Eine Mail, die der Server beim Abholen nicht lieferte - der naechste Lauf versucht sie wieder,
    #: nach `store.MAX_FETCH_ATTEMPTS` Versuchen wird sie uebersprungen (im Protokoll).
    stuck_uid = models.BigIntegerField(null=True, blank=True)
    stuck_attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("label",)

    def __str__(self):
        return self.label


class Message(CompanyOwned):
    INBOUND, OUTBOUND = "in", "out"
    DIRECTIONS = ((INBOUND, "empfangen"), (OUTBOUND, "gesendet"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mailbox = models.ForeignKey(Mailbox, on_delete=models.CASCADE, related_name="messages")
    direction = models.CharField(max_length=3, choices=DIRECTIONS, default=INBOUND)
    uid = models.BigIntegerField(null=True, blank=True)
    uidvalidity = models.BigIntegerField(null=True, blank=True)
    message_id = models.CharField(max_length=500, blank=True, default="", db_index=True)
    in_reply_to = models.CharField(max_length=500, blank=True, default="")
    references = models.TextField(blank=True, default="")
    #: Die Message-ID der ersten Mail der Unterhaltung - alle Mails eines Threads teilen sie.
    thread_key = models.CharField(max_length=500, db_index=True)
    subject = models.CharField(max_length=500, blank=True, default="")
    from_name = models.CharField(max_length=200, blank=True, default="")
    from_addr = models.CharField(max_length=254, blank=True, default="", db_index=True)
    reply_to = models.CharField(max_length=254, blank=True, default="")
    to = models.JSONField(default=list, blank=True)
    cc = models.JSONField(default=list, blank=True)
    date = models.DateTimeField(null=True, blank=True)
    text = models.TextField(blank=True, default="")
    #: Das HTML der Mail, bereinigt (`htmlview.sanitize`: ohne Skripte, Formulare, Stile von aussen) - leer, wenn sie
    #: keins hat. Angezeigt nur im abgeschotteten `iframe`, Bilder von aussen erst auf Klick (`htmlview.document`).
    html = models.TextField(blank=True, default="")
    #: Der Text kam aus HTML (bereinigt) - die Ansicht sagt es.
    from_html = models.BooleanField(default=False)
    #: Gekuerzt (Text zu lang, zu viele Teile, Anhang zu gross) - die Ansicht sagt es.
    truncated = models.BooleanField(default=False)
    #: Eine automatische Mail (Abwesenheit, Liste, Bounce) - Erweiterungen antworten darauf nie.
    automatic = models.BooleanField(default=False)
    #: Was der eigene Mailserver ueber den Absender sagt: `pass`, `fail` oder leer (`parse.sender_check`).
    sender_check = models.CharField(max_length=4, blank=True, default="")
    size = models.PositiveIntegerField(default=0)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-date", "-created_at")
        constraints = [
            models.UniqueConstraint(fields=("mailbox", "uidvalidity", "uid"), name="mail_message_uid",
                                    condition=models.Q(uid__isnull=False)),
        ]
        indexes = [models.Index(fields=("mailbox", "thread_key"), name="mail_thread_idx")]

    def __str__(self):
        return self.subject or self.message_id

    @property
    def sender_trusted(self) -> bool:
        """
        Darf eine Erweiterung den Absender beim Wort nehmen (Organisation, Ticket)? Nur empfangene. Kennt das
        Postfach die Kennung seines Mailservers (`authserv_id`), zaehlt nur eine bestandene Pruefung.
        """
        policy = self.mailbox.sender_check
        if policy == Mailbox.OFF:
            return True
        if policy == Mailbox.REQUIRE or self.mailbox.authserv_id.strip():
            return self.sender_check == "pass"
        return self.sender_check != "fail"

    @property
    def reply_address(self) -> str:
        """
        Wohin eine Antwort geht: `Reply-To` nur, wenn es zur Domain des Absenders gehoert - sonst an
        `From` (ein fremdes `Reply-To` lenkte die Antwort sonst unbemerkt um).
        """
        from .parse import domain

        if self.reply_to and domain(self.reply_to) == domain(self.from_addr):
            return self.reply_to
        return self.from_addr

    @property
    def reply_to_ignored(self) -> bool:
        return bool(self.reply_to) and self.reply_address != self.reply_to


def attachment_path(instance, filename: str) -> str:
    """`mail/<postfach>/<zufall>-<name>` - Name ohne Pfad und gefaehrliche Zeichen, sichere Endung."""
    base, ext = os.path.splitext(os.path.basename(filename or "datei"))
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-")[:80] or "datei"
    ext = ext.lower() if ext.lower() in SAFE_EXTENSIONS else ".bin"
    return f"mail/{instance.message.mailbox_id}/{uuid.uuid4().hex[:12]}-{safe}{ext}"


class Attachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="attachments")
    name = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField(default=0)
    #: Am Inhalt erkannt (Bilder, PDF), sonst `application/octet-stream`.
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    file = models.FileField(upload_to=attachment_path, max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)


class Link(models.Model):
    """Eine Mail an einem Ziel einer Erweiterung (`crm.organization`, `tickets.ticket` …)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="links")
    target = models.CharField(max_length=60)
    target_id = models.CharField(max_length=64)
    label = models.CharField(max_length=200, blank=True, default="")
    #: Von einer Erweiterung gesetzt (nach Adresse) - von Hand Gesetztes ersetzt sie nie.
    auto = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        constraints = [models.UniqueConstraint(fields=("message", "target", "target_id"), name="mail_link_unique")]
        indexes = [models.Index(fields=("target", "target_id"), name="mail_link_target_idx")]


class MailSettings(models.Model):
    """Einstellungen des Moduls - eine Zeile."""

    #: Minuten zwischen zwei Abrufen; 0 nur von Hand.
    interval_minutes = models.PositiveIntegerField(default=5)

    @classmethod
    def current(cls) -> "MailSettings":
        found = cls.objects.order_by("pk").first()
        return found if found is not None else cls.objects.create()
