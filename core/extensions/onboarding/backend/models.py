"""Der Fortschritt im Onboarding - je Benutzer und Schritt (`docs/roadmap/v1-3-8/onboarding.md`)."""

from __future__ import annotations

from django.conf import settings
from django.db import models


class OnboardingProgress(models.Model):
    DONE, PRACTICED, SKIPPED = "done", "practiced", "skipped"
    STATES = (DONE, PRACTICED, SKIPPED)

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="onboarding_progress")
    #: `crm.kunde-anlegen` - die Kennung beginnt mit dem Modul (oder der Erweiterung).
    step = models.CharField(max_length=120)
    state = models.CharField(max_length=20, choices=[(s, s) for s in STATES])
    at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("user", "step"), name="core_onboarding_once")]


class OnboardingModule(models.Model):
    """Ein Administrator schaltet das Onboarding eines Moduls ab (`crm`) - fuer alle Konten. Ohne Zeile: an."""

    module = models.CharField(max_length=60, unique=True)
    enabled = models.BooleanField(default=True)
    at = models.DateTimeField(auto_now=True)


class OnboardingSample(models.Model):
    """
    Beispieldaten eines Moduls im Betrieb (`platform/samples.py`): was entstand (Modell -> Kennungen), damit
    „Entfernen“ genau das loescht. Je Modul hoechstens ein Satz.
    """

    module = models.CharField(max_length=120, unique=True)
    rows = models.JSONField(default=dict)
    #: Was der Anbieter zurueckgab - die Beispieldaten anderer Module bauen darauf (das CRM vor den Tickets).
    result = models.JSONField(default=dict)
    count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    at = models.DateTimeField(auto_now_add=True)
