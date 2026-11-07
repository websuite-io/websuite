"""
Was das Modul Frappe sich merkt: welche Verbindung `frappe` die Instanz ist (eine Zeile).

Die Erweiterungen der anderen Module (`crm.frappe_crm`, `tickets.helpdesk`) waehlen ihre
Verbindung heute noch selbst; ohne eigene Wahl nehmen sie spaeter diese.
"""

from django.db import models


class FrappeSettings(models.Model):
    connection_id = models.CharField(max_length=36, blank=True, default="")

    class Meta:
        verbose_name_plural = "frappe settings"

    @classmethod
    def load(cls) -> "FrappeSettings":
        return cls.objects.get_or_create(pk=1)[0]
