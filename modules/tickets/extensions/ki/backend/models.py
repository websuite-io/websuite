"""
Antwortvorschlaege mit Freigabe (KI 0.3): ein Entwurf der KI am Ticket, den das Team sieht - und
nur das Team. Nichts davon geht an den Kunden, bis jemand „Uebernehmen“ drueckt und die Antwort
selbst abschickt; der Kunde sieht im Portal nichts von Entwuerfen (`modules/tickets/public` kennt
diese Tabelle nicht).
"""

from django.db import models

from core.backend.database.models import CompanySettings


class TicketsKiSettings(CompanySettings):
    """
    Gepflegt von Administratoren unter Tickets → Einstellungen - fuer alle (`pk=1`) oder je Unternehmen
    (Ticket 0.7, `CompanySettings`): ein Ticket nimmt die Einstellung seines Unternehmens.
    """

    #: Bei jedem neuen Anliegen eines Kunden einen Vorschlag erzeugen (als Aufgabe, nicht in der Anfrage).
    auto_suggest = models.BooleanField(default=False)

    @classmethod
    def load(cls) -> "TicketsKiSettings":
        """Die gemeinsame Einstellung."""
        return cls.shared()


class SuggestedReply(models.Model):
    PENDING = "pending"
    DRAFT = "draft"
    ACCEPTED = "accepted"
    DISCARDED = "discarded"
    FAILED = "failed"
    STATUSES = ((PENDING, "Wartet"), (DRAFT, "Entwurf"), (ACCEPTED, "Übernommen"), (DISCARDED, "Verworfen"),
                (FAILED, "Fehlgeschlagen"))
    #: Was auf der Ticketseite noch zaehlt.
    OPEN = (PENDING, DRAFT)

    ticket = models.ForeignKey("tickets.Ticket", on_delete=models.CASCADE, related_name="+")
    status = models.CharField(max_length=12, choices=STATUSES, default=PENDING)
    text = models.TextField(blank=True, default="")
    #: Warum es keinen Text gibt (`failed`) - ein Satz, ohne Interna.
    error = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["ticket", "status"], name="tickets_ki_reply_offen")]
