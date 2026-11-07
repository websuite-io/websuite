"""
Was der Kalender sich merkt: welche Kalender ein Administrator fuer alle Konten freigibt.

Die Verbindung `nextcloud` liest mit den Zugangsdaten eines Benutzers der Nextcloud - oft eines
Admins. Darum sehen Konten ohne Adminrecht nur die Kalender in `shared` (`<verbindung>:<pfad>`);
ohne Freigabe keinen (sicherer Standard).
"""

from django.db import models


class CalendarSharing(models.Model):
    shared = models.JSONField(default=list, blank=True)

    @classmethod
    def load(cls) -> "CalendarSharing":
        return cls.objects.get_or_create(pk=1)[0]

    @classmethod
    def values(cls) -> set[str]:
        found = cls.objects.filter(pk=1).values_list("shared", flat=True).first()
        return {str(v) for v in found or []}
