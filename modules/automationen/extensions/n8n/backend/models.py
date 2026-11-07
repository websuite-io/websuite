"""
Was die Erweiterung ueber n8n weiss: welche Verbindung, und den Zugang zur WebSuite dort.

Der Zugang (`credential_id`) ist eine Anmeldung „Header Auth“ in n8n mit einem Schluessel der
WebSuite - einmal angelegt, von allen Vorlagen genutzt.
"""

from django.db import models


class N8nSettings(models.Model):
    connection_id = models.CharField(max_length=36, blank=True, default="")
    credential_id = models.CharField(max_length=40, blank=True, default="")
    #: Die ersten Zeichen des Schluessels, den n8n dafuer bekam - zum Widerrufen, wenn die
    #: Verbindung wechselt (Sicherheits-Review 21.10.2026).
    key_prefix = models.CharField(max_length=16, blank=True, default="")

    @classmethod
    def load(cls) -> "N8nSettings":
        return cls.objects.get_or_create(pk=1)[0]
