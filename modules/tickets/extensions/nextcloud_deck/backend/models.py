"""
Was die Erweiterung sich merkt: Einstellungen, Labels der Kunden, Karten, Warteschlange.

- `DeckSettings` (eine Zeile je Unternehmen, Core 1.3.5 Stufe 6): Verbindung, Board, Spalte → Status,
  Eingangsspalte, Abstand. Jedes Unternehmen gleicht sein eigenes Board ab.
- `LabelMapping`: Label im Board → Organisation im CRM, je Konfiguration. Ein Label ohne
  Organisation wird nicht gespiegelt (interne Karten).
- `CardRef`: Ticket → Karte und ihre Spalte - zum Verschieben braucht Deck die alte Spalte.
- `Outbox`: was nach Deck muss (Karte, Kommentar, Verschieben, Anhang), mit der Konfiguration, an
  die es geht. Geht es nicht, bleibt es liegen und wird beim naechsten Abgleich nachgeholt.

**Kennung am Ticket.** `Ticket(external_source, external_id)` ist ueberall eindeutig, die Nummern
der Karten aber nur in einer Nextcloud. Die erste Konfiguration (`pk=1`, die von vor Stufe 6)
schreibt die Kartennummer wie bisher (`"100"`), jede weitere mit ihrer Kennung davor (`"2:100"`) -
so bleiben vorhandene Tickets unveraendert, und zwei Nextclouds geraten nie aneinander.
"""

from django.db import models

SOURCE = "nextcloud_deck"


class DeckSettings(models.Model):
    #: Das Unternehmen, dem diese Konfiguration gehoert (Core 1.3.5): Karten werden dort Tickets, und
    #: nur seine Tickets gehen auf dieses Board. Je Unternehmen hoechstens eine.
    company = models.OneToOneField("core.Company", on_delete=models.CASCADE, related_name="+")
    connection_id = models.CharField(max_length=36, blank=True, default="")
    board_id = models.PositiveIntegerField(null=True, blank=True)
    board_title = models.CharField(max_length=200, blank=True, default="")
    #: `{"<stack_id>": "open" | "in_progress" | "waiting" | "done"}`
    stack_status = models.JSONField(default=dict, blank=True)
    #: Wohin neue Tickets aus dem Portal kommen - leer: die erste Spalte mit Status „offen".
    inbox_stack_id = models.PositiveIntegerField(null=True, blank=True)
    interval_minutes = models.PositiveIntegerField(default=5)
    #: Nur Karten mit diesem Label sind Kundentickets (bei dir: „Kundenfeedback“); neue Karten
    #: bekommen es. Leer: jede Karte mit dem Label einer Organisation.
    ticket_label_id = models.PositiveIntegerField(null=True, blank=True)
    #: Karten mit diesem Label gelten als erledigt (bei dir: „Storniert“).
    cancelled_label_id = models.PositiveIntegerField(null=True, blank=True)
    #: Das Feld aus NocoDB an den Leads, dessen Wert der Name des Kunden-Labels ist
    #: (`Organisations-URL`, etwa `beispiel-gmbh-10012`). Leer oder nicht gefunden: der Name der Organisation.
    label_field = models.CharField(max_length=100, blank=True, default="Organisations-URL")
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")
    #: Was der letzte Abgleich getan hat - fuer die Einstellungen.
    last_report = models.JSONField(default=dict, blank=True)
    #: Wohin Anhaenge im Ordner des Kunden kommen (Deck 0.2) - leer: in den Ordner selbst.
    attachment_folder = models.CharField(max_length=100, blank=True, default="Inbox")

    class Meta:
        ordering = ("pk",)

    @classmethod
    def of_company(cls, company_id) -> "DeckSettings":
        """Die Konfiguration eines Unternehmens - ungespeichert, wenn es noch keine hat (`save()` legt sie an)."""
        return cls.objects.filter(company_id=company_id).first() or cls(company_id=company_id)

    def save(self, *args, **kwargs):
        if self.pk is None:
            self.pk = next_pk(type(self))
        super().save(*args, **kwargs)

    @classmethod
    def ready_ones(cls) -> list["DeckSettings"]:
        return [s for s in cls.objects.all() if s.ready]

    def company_pk(self) -> str:
        return str(self.company_id)

    @property
    def prefix(self) -> str:
        """Was vor der Kartennummer am Ticket steht - bei der ersten Konfiguration nichts (siehe oben)."""
        return "" if self.pk in (None, 1) else f"{self.pk}:"

    def external_id(self, card_id) -> str:
        return f"{self.prefix}{card_id}"

    @property
    def ready(self) -> bool:
        return bool(self.connection_id and self.board_id)


class LabelMapping(models.Model):
    settings = models.ForeignKey(DeckSettings, on_delete=models.CASCADE, related_name="labels")
    label_id = models.PositiveIntegerField()
    label_title = models.CharField(max_length=100, blank=True, default="")
    #: Die Organisation dieses Labels - leer: Karten mit nur diesem Label bleiben intern.
    organization = models.ForeignKey("crm.Organization", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+")
    #: Noch im Board? Verschwundene Labels bleiben stehen, damit eine Zuordnung nicht verloren geht.
    present = models.BooleanField(default=True)

    class Meta:
        ordering = ("label_title",)
        constraints = [models.UniqueConstraint(fields=("settings", "label_id"), name="deck_label_per_settings")]


class CardRef(models.Model):
    settings = models.ForeignKey(DeckSettings, on_delete=models.CASCADE, related_name="cards")
    ticket_id = models.UUIDField(unique=True)
    card_id = models.PositiveIntegerField()
    stack_id = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=("settings", "card_id"), name="deck_card_per_settings")]


class Outbox(models.Model):
    CREATE_CARD, COMMENT, MOVE, CANCEL, ATTACHMENT = "create_card", "comment", "move", "cancel", "attachment"
    KINDS = ((CREATE_CARD, "Karte anlegen"), (COMMENT, "Kommentar"), (MOVE, "Verschieben"), (CANCEL, "Stornieren"),
             (ATTACHMENT, "Anhang"))

    settings = models.ForeignKey(DeckSettings, on_delete=models.CASCADE, related_name="outbox")
    created_at = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(max_length=20, choices=KINDS)
    ticket_id = models.UUIDField()
    event_id = models.UUIDField(null=True, blank=True)
    #: Beim Anhang: welcher (`TicketAttachment`).
    attachment_id = models.UUIDField(null=True, blank=True)
    #: Was davon schon draussen ist - beim Anhang `{"file": pfad, "link": …, "card": true}`, damit ein
    #: zweiter Versuch nichts doppelt hochlaedt.
    state = models.JSONField(default=dict, blank=True)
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
