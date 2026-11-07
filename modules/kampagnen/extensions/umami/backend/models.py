"""
Der Zwischenspeicher fuer den Weg ueber die Seiten (Kampagnen 0.4, seit 21.10.2026 in dieser
Erweiterung). Die Tabelle heisst weiter `kampagnen_leadjourney` - beim Umzug wurde keine Zeile bewegt.

Seit CRM 0.7 eine Zeile je **Organisation**: der Weg aller ihrer Besucher-Kennungen (die Migration
`0002` hat die Zeilen der Leads je Organisation zusammengelegt, `0003` die Spalte `lead` entfernt).
"""

from django.conf import settings
from django.db import models

from core.backend.database.models import Owned


class LeadJourney(Owned):
    """Der Weg einer Organisation vor (und nach) ihren Anfragen, aus Umami - abgeholt beim Oeffnen."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    organization = models.OneToOneField("crm.Organization", null=True, on_delete=models.CASCADE, related_name="+")
    #: Die Kennungen, fuer die geholt wurde - aendern sie sich, wird neu geholt.
    visitor_ids = models.JSONField(default=list, blank=True)
    events = models.JSONField(default=list, blank=True)
    errors = models.JSONField(default=list, blank=True)
    fetched_at = models.DateTimeField()

    class Meta:
        db_table = "kampagnen_leadjourney"
