"""
Die Daten von „Tickets per Mail“ (`tickets.mail`).

- **Postfach fuer Tickets** (`TicketMailbox`): aus welchen Postfaechern von Mail Tickets entstehen -
  nur die Kennung, das Postfach selbst gehoert dem Modul Mail.
- **Ticket aus einer Mail** (`MailTicket`): an wen Antworten gehen - beim Anlegen festgehalten, nie
  „wer zuletzt schrieb“.
- **Ausgang** (`Outbox`): eine Antwort an den Kunden, die als Mail hinausgeht - mit Stand, damit ein
  Fehlschlag sichtbar ist und der Zeitplan es noch einmal versucht.
"""

import uuid

from django.db import models


class TicketMailbox(models.Model):
    mailbox_id = models.CharField(max_length=36, unique=True)
    #: Die Kategorie neuer Tickets aus diesem Postfach (Ticket 0.6) - danach weisen die Regeln zu.
    category = models.CharField(max_length=60, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class MailTicket(models.Model):
    """Ein Ticket aus einer Mail: das Postfach, die Mail, die es anlegte, und der Empfaenger der Antworten."""

    ticket_id = models.CharField(max_length=36, unique=True)
    mailbox_id = models.CharField(max_length=36)
    #: Die Mail, die das Ticket anlegte (Kennung in Mail).
    message_id = models.CharField(max_length=36, blank=True, default="")
    #: Wohin Antworten gehen - die Antwortadresse der ersten Mail (`reply_address` in Mail).
    recipient = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class Outbox(models.Model):
    PENDING, SENT, FAILED, REFUSED = "pending", "sent", "failed", "refused"
    STATES = ((PENDING, "wartet"), (SENT, "gesendet"), (FAILED, "gescheitert"), (REFUSED, "abgelehnt"))
    #: So oft versucht es der Zeitplan, dann bleibt es gescheitert.
    MAX_ATTEMPTS = 5

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket_id = models.CharField(max_length=36, db_index=True)
    event_id = models.CharField(max_length=36, unique=True)
    state = models.CharField(max_length=10, choices=STATES, default=PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True, default="")
    message_id = models.CharField(max_length=36, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at",)
