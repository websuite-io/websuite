"""
Was die Erweiterung sich merkt: eine Zeile Einstellungen.

Welche Diagramme aus Insights die WebSuite zeigt, legt ein Administrator fest (`released`, Namen der
Diagramme) - in Frage kommen nur solche, die in Insights fuer alle frei sind (`insights.py`).

Das Geheimnis fuer die Warnungen aus Insights (Kanal Webhook, `Authorization: Bearer …`) entsteht
beim ersten Laden und laesst sich in den Einstellungen erneuern. Dazu, was zuletzt ankam - fuer die
Einstellungsseite.
"""

import secrets

from django.db import models


def new_secret() -> str:
    return "ins_" + secrets.token_urlsafe(32)


class InsightsSettings(models.Model):
    #: Das Geheimnis, das Insights im Kopf `Authorization: Bearer …` mitschickt.
    webhook_secret = models.CharField(max_length=80, default=new_secret)
    alerts_received = models.PositiveIntegerField(default=0)
    last_alert_at = models.DateTimeField(null=True, blank=True)
    last_alert_title = models.CharField(max_length=200, blank=True, default="")
    last_error = models.CharField(max_length=300, blank=True, default="")
    #: Die Namen der Diagramme, die ein Administrator freigegeben hat - nur diese zeigt die WebSuite.
    released = models.JSONField(default=list, blank=True)

    @classmethod
    def load(cls) -> "InsightsSettings":
        return cls.objects.get_or_create(pk=1)[0]
