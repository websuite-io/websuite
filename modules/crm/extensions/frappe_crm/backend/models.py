"""
Was die Erweiterung sich merkt: Einstellungen, welcher Satz drueben wie heisst, Warteschlange.

- `FrappeCrmSettings` (eine Zeile): Verbindung, Abstand, bis wohin je Art geschickt und bis wohin
  die Deals geholt sind.
- `RecordRef`: Organisation, Kontakt, Deal oder Aktivitaet hier → Name drueben (*CRM Organization*,
  *Contact*, *CRM Deal*, *FCRM Note*), mit dem Stand, der zuletzt hinuebergeschickt wurde. Seit CRM 0.9
  gibt es **einen Deal je Organisation** (`deal`, `record_id` ist die Organisation); `lead` steht nur
  noch fuer Deals alter Leads, die die Warteschlange drueben loescht (Migration `0003`).
- `Outbox`: was nach Frappe CRM muss - je Satz hoechstens ein Eintrag; geht es nicht, bleibt er
  liegen und wird beim naechsten Abgleich nachgeholt.
"""

from django.db import models

KINDS = (("organization", "Organisation"), ("contact", "Kontakt"), ("deal", "Deal"), ("activity", "Aktivität"),
         ("lead", "Lead (alt)"))


class FrappeCrmSettings(models.Model):
    connection_id = models.CharField(max_length=36, blank=True, default="")
    interval_minutes = models.PositiveIntegerField(default=5)
    #: `{art: updated_at}` - bis wohin geschickt ist; leer: alles (nach dem Einrichten).
    pushed_until = models.JSONField(default=dict, blank=True)
    #: `modified` des zuletzt geholten Deals, wie Frappe es schreibt.
    deals_modified = models.CharField(max_length=40, blank=True, default="")
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")
    last_report = models.JSONField(default=dict, blank=True)

    @classmethod
    def load(cls) -> "FrappeCrmSettings":
        return cls.objects.get_or_create(pk=1)[0]

    @property
    def ready(self) -> bool:
        return bool(self.connection_id)


class RecordRef(models.Model):
    kind = models.CharField(max_length=20, choices=KINDS)
    record_id = models.UUIDField()
    #: Der Name drueben - in Frappe zugleich die Kennung.
    remote_name = models.CharField(max_length=140)
    #: `updated_at` des Satzes beim letzten Schicken - Gleiches wird nicht noch einmal geschickt.
    pushed_updated_at = models.CharField(max_length=40, blank=True, default="")
    #: Nur bei Deals: der Status, den Frappe CRM zuletzt von hier bekam.
    pushed_status = models.CharField(max_length=30, blank=True, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=("kind", "record_id"), name="frappe_crm_ref_unique")]


class Outbox(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(max_length=20, choices=KINDS)
    record_id = models.UUIDField()
    deleted = models.BooleanField(default=False)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ("created_at",)
        constraints = [models.UniqueConstraint(fields=("kind", "record_id"), name="frappe_crm_outbox_unique")]
