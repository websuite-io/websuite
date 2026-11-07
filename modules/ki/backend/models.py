"""
Die Unterhaltungen mit der KI - je Konto, nur der Besitzer sieht sie (`Table(scope="owner")`).

`Message.user` steht doppelt (die Unterhaltung kennt ihn schon): so filtern `/api/db` und die
Sicherung des Kontos beide Tabellen gleich nach `user`, ohne Sonderweg ueber die Unterhaltung.
"""

import uuid

from django.conf import settings
from django.db import models


class KiSettings(models.Model):
    """Welche Verbindung der Chat nimmt - eine Zeile (`pk=1`), gepflegt von Administratoren."""

    connection_id = models.CharField(max_length=36, blank=True, default="")
    # Grenzen (KI 1.0, `limits.py`) - Vorgaben und Spannen dort.
    #: So viele Zeichen Verlauf gehen hoechstens an den Dienst; aeltere Nachrichten fallen weg.
    history_chars = models.PositiveIntegerField(default=60_000)
    #: So lange darf eine Antwort samt Werkzeugrunden laufen (Sekunden).
    answer_seconds = models.PositiveIntegerField(default=300)
    #: Anfragen und Token je Konto und Tag, wenn ein Konto keine eigene Grenze hat - 0: keine Grenze.
    daily_requests = models.PositiveIntegerField(default=300)
    daily_tokens = models.PositiveBigIntegerField(default=0)

    @classmethod
    def load(cls) -> "KiSettings":
        return cls.objects.get_or_create(pk=1)[0]


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    title = models.CharField(max_length=200, blank=True, default="")
    #: Das gewaehlte Modell - leer: die Vorgabe der Verbindung.
    model = models.CharField(max_length=200, blank=True, default="")
    #: Die MCP-Verbindungen, deren Werkzeuge in diesem Chat mitlaufen (KI 0.4) - Kennungen; leer: keine.
    tool_connections = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class Message(models.Model):
    USER = "user"
    ASSISTANT = "assistant"
    ROLES = ((USER, "Benutzer"), (ASSISTANT, "KI"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    role = models.CharField(max_length=10, choices=ROLES)
    content = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["user", "role", "created_at"], name="ki_message_bremse")]


class ToolCall(models.Model):
    """
    Ein Werkzeugaufruf des Modells im Chat (KI 0.4) - an der Antwort, die ihn verlangt hat.

    Nicht in `/api/db` und nicht in der Sicherung: der Browser kann hier nichts schreiben. Ein
    aenderndes Werkzeug wartet als `pending`, bis das Konto ueber `/api/ki/chat/confirm` bestaetigt
    (einmalig, bis `expires_at`, nur fuer diese Unterhaltung). `result` ist, was das Modell als
    Antwort des Werkzeugs bekommt - gekuerzte Daten des fremden Servers.
    """

    PENDING, RUNNING, OK, ERROR, CANCELLED, EXPIRED = "pending", "running", "ok", "error", "cancelled", "expired"
    STATES = ((PENDING, PENDING), (RUNNING, RUNNING), (OK, OK), (ERROR, ERROR), (CANCELLED, CANCELLED),
              (EXPIRED, EXPIRED))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="tool_calls")
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    #: Die Kennung des Aufrufs beim Modell (`tool_calls[].id`) - so findet die Antwort zurueck.
    call_id = models.CharField(max_length=100)
    #: Der Name, wie ihn das Modell kennt (`<kuerzel>__<werkzeug>`, fuer OpenAI bereinigt).
    name = models.CharField(max_length=128)
    connection_id = models.CharField(max_length=36, blank=True, default="")
    connection_label = models.CharField(max_length=100, blank=True, default="")
    tool = models.CharField(max_length=128, blank=True, default="")
    title = models.CharField(max_length=200, blank=True, default="")
    writes = models.BooleanField(default=False)
    #: Die Argumente als Text, wie das Modell sie geschickt hat (fuer den Verlauf an das Modell).
    arguments = models.TextField(blank=True, default="")
    status = models.CharField(max_length=10, choices=STATES, default=RUNNING)
    result = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["conversation", "status"], name="ki_toolcall_offen")]


class KiUsage(models.Model):
    """
    Verbrauch je Konto und Tag (KI 1.0, `limits.py`): Anfragen an den Dienst und Token, wenn er sie
    meldet. `user` leer: Aufgaben im Hintergrund (der Anbieter des Servers). Nicht in `/api/db` und
    nicht in der Sicherung des Kontos - sonst setzte Einspielen den Zaehler zurueck.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="+")
    day = models.DateField()
    requests = models.PositiveIntegerField(default=0)
    tokens = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "day"], name="ki_usage_je_tag"),
            models.UniqueConstraint(fields=["day"], condition=models.Q(user__isnull=True), name="ki_usage_server_je_tag"),
        ]


class KiAccountLimit(models.Model):
    """Eigene Grenzen eines Kontos je Tag (KI 1.0) - leer: die Vorgabe aus `KiSettings`, 0: keine Grenze."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    daily_requests = models.PositiveIntegerField(null=True, blank=True)
    daily_tokens = models.PositiveBigIntegerField(null=True, blank=True)
