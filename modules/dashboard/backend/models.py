"""
Vorlagen für Seiten des Dashboards (Dashboard 0.4) - die einzige Tabelle des Moduls.

Die Anordnung selbst bleibt je Konto in den Modul-Einstellungen (`ModuleSettings`). Eine **Vorlage**
ist eine Seite zum Weitergeben: ihr Besitzer speichert eine Seite als Vorlage und gibt sie mit dem
Baustein „Teilen“ des Core (`core.Share`, `Table(sharable=True)`) für Gruppen frei. Wer sie sieht,
legt sich eine Kopie als neue Seite an - die Kopie gehört dann ihm.

**Vorgabe je Gruppe:** Setzt jemand mit dem Recht `dashboard.vorgabe` `default_since`, bekommen
Konten der freigegebenen Gruppen die Vorlage als Startseite, solange sie selbst noch nichts
angeordnet haben, und können jederzeit „auf Vorgabe zurücksetzen“. Ein Zeitpunkt statt eines
Schalters: gelten mehrere, gilt die neueste - und ein leerer Wert ist „keine Vorgabe“, auch in einer
Sicherung (`check_write_rights` übergeht leere Werte).
"""

from django.db import models

from core.backend.database.models import Owned


class BoardTemplate(Owned):
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=200, blank=True, default="")
    #: Die Widgets der Seite, wie in der Anordnung (`[{id, type, w, h, config?}]`) - geprüft von `state.py`.
    widgets = models.JSONField(default=list, blank=True)
    #: Seit wann die Vorlage Vorgabe der Gruppen ist, für die sie freigegeben ist - leer: keine Vorgabe.
    default_since = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name
