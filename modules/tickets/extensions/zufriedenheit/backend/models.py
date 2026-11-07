"""
Die Bewertungen der Kunden (`tickets.zufriedenheit`) - eine Zeile je Ticket.

Angelegt, wenn das Ticket zum ersten Mal erledigt ist (`ratings.on_ticket_event`) oder wenn der Kunde im
Portal bewertet. Der Link in der Mail traegt ein Geheimnis wie ein Anmeldelink des Core
(`platform.access.new_secret`, 256 Bit); gespeichert ist nur sein SHA-256 (`token_hash`). Er gilt einmal
und `VALID_DAYS` Tage. Bewertet ist bewertet: danach aendert sie niemand mehr.
"""

import uuid

from django.conf import settings
from django.db import models


class TicketRating(models.Model):
    MAIL, PORTAL = "mail", "portal"
    VIA = ((MAIL, "Link in der Mail"), (PORTAL, "Portal"))
    #: So lange gilt der Link in der Mail.
    VALID_DAYS = 30
    MAX_COMMENT = 2000

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.OneToOneField("tickets.Ticket", on_delete=models.CASCADE, related_name="+")
    token_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    #: An wen die Mail ging - leer, wenn keine ging (kein Kontakt mit Adresse, kein Mailserver).
    sent_to = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    comment = models.TextField(blank=True, default="")
    rated_at = models.DateTimeField(null=True, blank=True)
    via = models.CharField(max_length=10, choices=VIA, blank=True, default="")
    #: Wer im Portal bewertete - leer beim Link (der Empfaenger der Mail hat oft kein Konto).
    rated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="+")

    class Meta:
        ordering = ("-created_at",)
