"""
Bausteine im Portal (`kundenportal.bausteine` 0.1): welche Bausteine das Team fuers Portal freigegeben hat.

- **Freigabe** (`AssetRelease`): je Baustein hoechstens eine - alle Fragen (`question_ids` leer/`None`) oder
  nur bestimmte. Stand *wartet auf Kunde* (`waiting`) oder *gesendet* (`sent`, der Kunde hat abgeschickt;
  danach liest er nur noch). Das Team gibt erneut frei, um weitere Antworten zu bekommen, oder beendet die
  Freigabe (die Zeile geht). Der Baustein selbst lebt in `projekte.bausteine`; hier steht nur seine Kennung -
  welcher Organisation und welchem Unternehmen er gehoert, prueft deren Anbieter bei jeder Anfrage.

Was ein Kunde hochlaedt, zaehlt der Ereignisspeicher (`kundenportal.bausteine.uploaded` mit `size`) - fuer die
Grenze je Tag des Portals, auch fuer Dateien, die er wieder entfernt hat (wie `kundenportal.dokumente`).
"""

import uuid

from django.conf import settings
from django.db import models


class AssetRelease(models.Model):
    WAITING, SENT = "waiting", "sent"
    STATES = ((WAITING, "wartet auf Kunde"), (SENT, "gesendet"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    asset_id = models.CharField(max_length=64, unique=True)
    #: Die freigegebenen Fragen - `None`: alle (auch solche, die die Art spaeter bekommt).
    question_ids = models.JSONField(null=True, blank=True)
    state = models.CharField(max_length=10, choices=STATES, default=WAITING)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    released_at = models.DateTimeField()
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+")
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-released_at",)

    def __str__(self):
        return f"Freigabe {self.asset_id}"

