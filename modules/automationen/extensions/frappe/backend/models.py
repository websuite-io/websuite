"""
Was die Erweiterung sich merkt (eine Zeile): das Token in der Adresse des Webhooks, das Geheimnis,
mit dem Frappe signiert, und die gewaehlten Ausloeser (DocType und Ereignis) samt Stand der
Webhooks drueben.
"""

from __future__ import annotations

import secrets

from django.db import models


class FrappeAutomationSettings(models.Model):
    #: Steht in der Adresse des Webhooks (`/api/automationen/frappe/hook/<token>/<ereignis>`).
    token = models.CharField(max_length=64, blank=True, default="")
    #: Das Geheimnis des Webhooks in Frappe - damit signiert Frappe jede Anfrage (HMAC-SHA256).
    secret = models.CharField(max_length=64, blank=True, default="")
    #: `[{doctype, event, fields, webhook, state, error}]` - die gewaehlten Ausloeser.
    triggers = models.JSONField(default=list, blank=True)
    synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True, default="")

    def renew(self) -> None:
        """Neues Token und Geheimnis - die alten Webhooks drueben gelten ab sofort nicht mehr."""
        self.token, self.secret = secrets.token_urlsafe(24), secrets.token_urlsafe(32)
        self.save(update_fields=["token", "secret"])

    @classmethod
    def load(cls) -> "FrappeAutomationSettings":
        row, _ = cls.objects.get_or_create(pk=1)
        if not row.token or not row.secret:
            row.token = row.token or secrets.token_urlsafe(24)
            row.secret = row.secret or secrets.token_urlsafe(32)
            row.save(update_fields=["token", "secret"])
        return row
