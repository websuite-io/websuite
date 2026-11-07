"""Eine gespeicherte Auswertung - Name und Beschreibung (`spec`), gerechnet wird bei jedem Oeffnen."""

import uuid

from django.conf import settings
from django.db import models


class Insight(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    #: Was gerechnet wird - `core/backend/platform/event_query.py` (`type`, `kinds`, `filters` …).
    spec = models.JSONField(default=dict)
    #: Wer sie angelegt hat; aendern und loeschen duerfen er und Administratoren.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    #: Alle mit Zugang zum Modul sehen sie - sonst nur, wer sie anlegte.
    shared = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
