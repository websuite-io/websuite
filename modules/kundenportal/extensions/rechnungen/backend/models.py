"""Wie die Rechnungen im Portal erscheinen - eine Zeile fuer alle Kunden, von Admins gestellt."""

from django.db import models


class InvoicePortalSettings(models.Model):
    #: Eigene Seite „Rechnungen“ mit allen Rechnungen und Eintrag in der Seitenleiste des Portals.
    #: Aus (Vorgabe): Rechnungen nur bei ihrer Leistung, offene auf der Uebersicht.
    own_page = models.BooleanField(default=False)

    @classmethod
    def load(cls) -> "InvoicePortalSettings":
        return cls.objects.get_or_create(pk=1)[0]
