from django.db import models


class Footer(models.Model):
    """
    Links und Support der Instanz - eine Zeile fuer alle.

    Anders als die Modul-Einstellungen (je Konto) gilt das hier fuer jeden, der
    sich anmeldet; aendern darf es nur ein Administrator. Uebernommen aus der
    Fusszeile des WebSuite-Frontends (`FooterSettings`). Seit dem 21.10.2026 in der
    Erweiterung `desktop.support`; die Tabelle heisst weiter `desktop_footer`.
    """

    #: `[{"label": "...", "url": "..."}]`, in der gezeigten Reihenfolge.
    links = models.JSONField(default=list, blank=True)
    support_label = models.CharField(max_length=120, blank=True, default="")
    support_contact = models.CharField(max_length=120, blank=True, default="")
    support_email = models.CharField(max_length=254, blank=True, default="")
    support_phone = models.CharField(max_length=60, blank=True, default="")
    support_hours = models.CharField(max_length=200, blank=True, default="")
    support_url = models.CharField(max_length=500, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "desktop_footer"

    @classmethod
    def current(cls) -> "Footer":
        footer = cls.objects.order_by("id").first()
        return footer or cls()
