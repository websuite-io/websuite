"""
Was die Erweiterung sich merkt: Einstellungen, Kunden, Warteschlange.

- `HelpdeskSettings` (eine Zeile je Unternehmen, Core 1.3.5 Stufe 6): Verbindung, Abstand, bis wohin
  abgeglichen ist. Jedes Unternehmen kann seinen eigenen Helpdesk haben.
- `CustomerMapping`: Kunde im Helpdesk (*HD Customer*) → Organisation im CRM, je Konfiguration. Ein
  Kunde ohne Organisation wird nicht gespiegelt (seine Tickets bleiben im Helpdesk).
- `Outbox`: was in den Helpdesk muss (Ticket, Antwort, Status), mit der Konfiguration, an die es geht.
  Geht es nicht, bleibt es liegen und wird beim naechsten Abgleich nachgeholt.

Welches Ticket im Helpdesk zu welchem hier gehoert, steht am Ticket selbst
(`external_source="helpdesk"`, `external_id` = Name des *HD Ticket*). Die Namen sind nur in einem
Helpdesk eindeutig: die erste Konfiguration (`pk=1`, die von vor Stufe 6) schreibt den Namen wie
bisher (`"17"`), jede weitere mit ihrer Kennung davor (`"2:17"`).
"""

from django.db import models

SOURCE = "helpdesk"


class HelpdeskSettings(models.Model):
    #: Das Unternehmen, dem diese Konfiguration gehoert (Core 1.3.5): Tickets von drueben landen dort, und
    #: nur seine Tickets gehen in diesen Helpdesk. Je Unternehmen hoechstens eine.
    company = models.OneToOneField("core.Company", on_delete=models.CASCADE, related_name="+")
    connection_id = models.CharField(max_length=36, blank=True, default="")
    interval_minutes = models.PositiveIntegerField(default=2)
    #: `modified` des zuletzt gesehenen Tickets, wie Frappe es schreibt - der naechste Abgleich holt
    #: nur, was danach geaendert wurde. Leer: alles (nach dem Einrichten und nach neuen Zuordnungen).
    last_modified = models.CharField(max_length=40, blank=True, default="")
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")
    #: Was der letzte Abgleich getan hat - fuer die Einstellungen.
    last_report = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("pk",)

    @classmethod
    def of_company(cls, company_id) -> "HelpdeskSettings":
        """Die Konfiguration eines Unternehmens - ungespeichert, wenn es noch keine hat (`save()` legt sie an)."""
        return cls.objects.filter(company_id=company_id).first() or cls(company_id=company_id)

    @classmethod
    def ready_ones(cls) -> list["HelpdeskSettings"]:
        return [s for s in cls.objects.all() if s.ready]

    def save(self, *args, **kwargs):
        if self.pk is None:
            self.pk = next_pk(type(self))
        super().save(*args, **kwargs)

    def company_pk(self) -> str:
        return str(self.company_id)

    @property
    def prefix(self) -> str:
        """Was vor dem Namen des *HD Ticket* am Ticket steht - bei der ersten Konfiguration nichts."""
        return "" if self.pk in (None, 1) else f"{self.pk}:"

    def external_id(self, name) -> str:
        return f"{self.prefix}{name}"

    def remote_name(self, external_id: str) -> str:
        """Der Name im Helpdesk zu einer Kennung am Ticket - ohne den Vorsatz der Konfiguration."""
        return external_id[len(self.prefix):] if self.prefix and external_id.startswith(self.prefix) else external_id

    @property
    def ready(self) -> bool:
        return bool(self.connection_id)


class CustomerMapping(models.Model):
    settings = models.ForeignKey(HelpdeskSettings, on_delete=models.CASCADE, related_name="customers")
    #: Der Name des *HD Customer* - in Frappe zugleich seine Kennung (je Helpdesk).
    customer = models.CharField(max_length=140)
    organization = models.ForeignKey("crm.Organization", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+")
    #: Noch im Helpdesk? Verschwundene bleiben stehen, damit eine Zuordnung nicht verloren geht.
    present = models.BooleanField(default=True)

    class Meta:
        ordering = ("customer",)
        constraints = [models.UniqueConstraint(fields=("settings", "customer"), name="helpdesk_customer_per_settings")]


class Outbox(models.Model):
    CREATE_TICKET, REPLY, STATUS, CANCEL, ATTACH = "create_ticket", "reply", "status", "cancel", "attach"
    KINDS = ((CREATE_TICKET, "Ticket anlegen"), (REPLY, "Antwort"), (STATUS, "Status"), (CANCEL, "Stornieren"),
             (ATTACH, "Anhang"))

    settings = models.ForeignKey(HelpdeskSettings, on_delete=models.CASCADE, related_name="outbox")
    created_at = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(max_length=20, choices=KINDS)
    ticket_id = models.UUIDField()
    #: Bei `reply` der Eintrag, bei `attach` der Anhang.
    event_id = models.UUIDField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ("created_at",)


def next_pk(model) -> int:
    """
    Die naechste Kennung von Hand: die erste Zeile legte `load()` frueher mit `pk=1` an, und
    PostgreSQL zaehlt seine Folge dabei nicht weiter - ein `create()` ohne Kennung stiesse auf 1.
    """
    from django.db.models import Max

    return (model.objects.aggregate(top=Max("pk"))["top"] or 0) + 1
