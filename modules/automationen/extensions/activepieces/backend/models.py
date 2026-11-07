"""
Was die Erweiterung ueber Activepieces weiss: welche Verbindung, und welchen Schluessel der WebSuite
Activepieces bekam.

Der Schluessel liegt dort als Verbindung „WebSuite“ (geheimer Text, Kennung `websuite`) - einmal
angelegt, von allen Vorlagen genutzt. Hier steht nur sein Anfang, zum Widerrufen.
"""

from django.db import models


class ActivepiecesSettings(models.Model):
    connection_id = models.CharField(max_length=36, blank=True, default="")
    #: Die ersten Zeichen des Schluessels, den Activepieces bekam - zum Widerrufen, wenn die
    #: Verbindung wechselt.
    key_prefix = models.CharField(max_length=16, blank=True, default="")

    @classmethod
    def load(cls) -> "ActivepiecesSettings":
        return cls.objects.get_or_create(pk=1)[0]
