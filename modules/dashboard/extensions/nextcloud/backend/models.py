"""
Was die Deck-Aufgaben sich merken: welche Boards ein Administrator fuer alle Konten freigibt.

Die Verbindung `nextcloud` liest mit den Zugangsdaten eines Benutzers der Nextcloud - oft eines
Admins. Darum sehen Konten ohne Adminrecht nur die Boards in `shared` (`<verbindung>:<board>`);
ohne Freigabe keines (sicherer Standard).
"""

from django.db import models


class DeckSharing(models.Model):
    shared = models.JSONField(default=list, blank=True)

    @classmethod
    def load(cls) -> "DeckSharing":
        return cls.objects.get_or_create(pk=1)[0]

    @classmethod
    def values(cls) -> set[str]:
        found = cls.objects.filter(pk=1).values_list("shared", flat=True).first()
        return {str(v) for v in found or []}
