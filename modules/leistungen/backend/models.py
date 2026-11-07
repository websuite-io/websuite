"""
Produkt und Leistung.

**Produkt** - der Katalog: was der Betrieb verkauft (Server, Webseite, Wartung, Rack …), mit
Vorgaben für Preis und Zahlungsart. Kennung `P{n}`, `n` zählt über alle Produkte, vergeben beim
ersten Speichern und danach nie geändert.

**Leistung** - was ein Kunde gekauft hat: an einer Organisation aus dem CRM, wahlweise nach einem
Produkt aus dem Katalog. Eine Kennung bekommt sie noch nicht; das Schema dafür ist offen.

**Gemeinsame Daten.** Wie im CRM sieht jedes Konto alles; `user` heisst „angelegt von" und wird
beim Entfernen eines Kontos nur geleert.

**Organisation und Kontakt.** Fremdschlüssel als Text (`"crm.Organization"`) - importiert wird aus
dem CRM nichts. Eine Leistung gehört zu genau einer Organisation; wird die gelöscht, fallen ihre
Leistungen mit (wie die Kontakte im CRM). Ein Kontakt muss zur selben Organisation gehören.

**Unternehmen** (Core 1.3.5, Stufe 3). Eine Leistung gehört dem Unternehmen, in dem sie verkauft wird
(`CompanyOwned`: das gewählte, unter „Alle“ das im Formular; ohne Angabe das ihrer Organisation). Bei
getrennter Kundenkartei muss die Organisation demselben Unternehmen gehören. Der **Katalog ist
gemeinsam**: ein Produkt (`P{n}`) gibt es einmal für alle Unternehmen - Nummern, Vorlagen und Preise
wären sonst je Unternehmen doppelt zu pflegen, und die Projektnummer (`O…P1001PR4`) soll dasselbe
Produkt in jedem Unternehmen gleich nennen.
"""

import re
import uuid
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.db.models import Max

from core.backend.database.errors import DataRuleError
from core.backend.database.models import CompanyOwned, Owned
from core.backend.i18n import tr
from modules.crm.public import organization_company, organization_fits_company

ONE_TIME, MONTHLY, QUARTERLY, YEARLY, INSTALLMENTS = "one_time", "monthly", "quarterly", "yearly", "installments"
#: Zahlungsarten - müssen zu `BILLINGS` in `frontend/lib/billing.ts` passen.
BILLINGS = (
    (ONE_TIME, "Einmalig"),
    (MONTHLY, "Monatlich"),
    (QUARTERLY, "Vierteljährlich"),
    (YEARLY, "Jährlich"),
    (INSTALLMENTS, "In Raten"),
)


def _money(value, name: str):
    """Ein Betrag als `Decimal` mit zwei Stellen - leer bleibt leer, Unsinn ist ein `DataRuleError`."""
    if value in (None, ""):
        return None
    try:
        amount = Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError):
        raise DataRuleError(tr("{name} ist kein Betrag.", name=name)) from None
    if not amount.is_finite() or abs(amount) >= Decimal("1e10"):
        raise DataRuleError(tr("{name} ist kein Betrag.", name=name))
    return amount.quantize(Decimal("0.01"))


#: Wie Rechnungsnummern aussehen - aus ERPNext `ACC-SINV-2026-00012`, in der Demo `DEMO-RE-2026-002`.
INVOICE_NUMBER = re.compile(r"[A-Za-z0-9._/-]{1,140}")
#: Mehr Rechnungen hat keine Leistung - auch ein Retainer über Jahre nicht.
MAX_INVOICES = 200


def invoice_numbers(value) -> list[str]:
    """
    Die Rechnungsnummern einer Leistung: eine Liste von Texten, je höchstens 140 Zeichen aus
    Buchstaben, Ziffern und `._/-`, höchstens 200. Doppelte fallen weg, die Reihenfolge bleibt.
    Leer (`None`) ist eine leere Liste; alles andere ist ein `DataRuleError`.
    """
    if value in (None, ""):
        return []
    if not isinstance(value, (list, tuple)):
        raise DataRuleError(tr("Die Rechnungen sind keine Liste von Rechnungsnummern."))
    numbers: list[str] = []
    for item in value:
        text = item.strip() if isinstance(item, str) else None
        if not text or not INVOICE_NUMBER.fullmatch(text):
            raise DataRuleError(tr("{value} ist keine Rechnungsnummer.", value=str(item)[:60]))
        if text not in numbers:
            numbers.append(text)
    if len(numbers) > MAX_INVOICES:
        raise DataRuleError(tr("Höchstens {count} Rechnungen je Leistung.", count=MAX_INVOICES))
    return numbers


def project_id(value):
    """
    Die Kennung des Projekts einer Leistung als `UUID` - leer bleibt leer, sonst ein `DataRuleError`.
    Ob es das Projekt gibt, weiss das Modul nicht (es kennt die Projekte nicht); das Portal zeigt
    ohnehin nur Projekte, die die Projekte selbst für die Organisation herausgeben.
    """
    if value in (None, ""):
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value).strip())
    except (ValueError, AttributeError):
        raise DataRuleError(tr("{value} ist keine Projekt-Kennung.", value=str(value)[:60])) from None


def _choice(value, choices, name: str):
    if value not in dict(choices):
        raise DataRuleError(tr("{name} {value} gibt es nicht.", name=name, value=value))


class Product(Owned):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    #: Laufende Nummer über alle Produkte.
    number = models.PositiveIntegerField(null=True, blank=True, unique=True)
    display_id = models.CharField(max_length=40, blank=True, default="", editable=False, db_index=True)
    name = models.CharField(max_length=200)
    #: Kurz und frei („Hosting“, „Webseite“) - eigene Felder je Art kommen später.
    category = models.CharField(max_length=80, blank=True, default="")
    description = models.TextField(blank=True, default="")
    #: Netto, als Vorgabe für neue Leistungen.
    default_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    default_billing = models.CharField(max_length=20, choices=BILLINGS, default=ONE_TIME)
    #: Etwa der Ordner mit Vorlagen - nur als Link, im Browser über `safeHref`.
    template_url = models.URLField(max_length=500, blank=True, default="")
    #: Inaktive Produkte stehen nicht mehr zur Auswahl; vergebene Leistungen bleiben.
    active = models.BooleanField(default=True)
    #: Die Kennung in einem anderen System, aus dem das Produkt übernommen wurde (NocoDB: die Id) -
    #: damit eine zweite Übernahme nichts doppelt anlegt. Leer: hier angelegt.
    external_id = models.CharField(max_length=100, blank=True, default="", db_index=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            # Eine Kennung drüben ist eine Zeile hier - leer heisst „hier angelegt“ und darf oft vorkommen.
            models.UniqueConstraint(fields=("external_id",), condition=~models.Q(external_id=""),
                                    name="leistungen_product_external_id_unique"),
        ]

    def __str__(self):
        return f"{self.display_id} {self.name}"

    def save(self, *args, **kwargs):
        self.default_price = _money(self.default_price, tr("Der Preis"))
        _choice(self.default_billing, BILLINGS, tr("Zahlungsart"))
        # Nur Web-Adressen - `javascript:` und Ähnliches kommen gar nicht erst in die Daten.
        self.template_url = (self.template_url or "").strip()
        if self.template_url and not self.template_url.lower().startswith(("https://", "http://")):
            raise DataRuleError(tr("Vorlagen brauchen eine Adresse mit https://."))
        if self.display_id:
            return super().save(*args, **kwargs)
        # Eine Zahl, die schon dabei ist (Sicherung), bleibt, wenn sie frei ist.
        if self.number and not Product.objects.filter(number=self.number).exclude(pk=self.pk).exists():
            self.display_id = f"P{self.number}"
            return super().save(*args, **kwargs)
        # Die nächste Nummer - zwei gleichzeitige Anlagen versuchen es erneut.
        for _ in range(5):
            self.number = (Product.objects.exclude(pk=self.pk).aggregate(m=Max("number"))["m"] or 0) + 1
            self.display_id = f"P{self.number}"
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if Product.objects.filter(number=self.number).exclude(pk=self.pk).exists():
                    continue
                raise
        raise DataRuleError(tr("Keine freie Produktnummer gefunden."))


class Service(Owned, CompanyOwned):
    """Eine Leistung - was ein Kunde gekauft hat."""

    PLANNED, ACTIVE, CANCELLED, ENDED = "planned", "active", "cancelled", "ended"
    STATUSES = (
        (PLANNED, "Geplant"),
        (ACTIVE, "Läuft"),
        (CANCELLED, "Gekündigt"),
        (ENDED, "Beendet"),
    )
    OPEN, PAID, OVERDUE = "open", "paid", "overdue"
    PAYMENT_STATUSES = (
        (OPEN, "Offen"),
        (PAID, "Bezahlt"),
        (OVERDUE, "Überfällig"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    organization = models.ForeignKey("crm.Organization", on_delete=models.CASCADE, related_name="+")
    contact = models.ForeignKey("crm.Contact", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    #: Aus dem Katalog - ein gelöschtes Produkt lässt seine Leistungen stehen.
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL, related_name="services")
    title = models.CharField(max_length=200)
    price_net = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    billing = models.CharField(max_length=20, choices=BILLINGS, default=ONE_TIME)
    #: Anzahl der Raten - nur bei `installments`, sonst leer.
    installments = models.PositiveIntegerField(null=True, blank=True)
    sold_on = models.DateField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    #: Kündigungsfrist in Monaten.
    notice_months = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default=ACTIVE, db_index=True)
    #: Leer heisst: nicht erfasst.
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUSES, blank=True, default="")
    sold_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    notes = models.TextField(blank=True, default="")
    #: Belegnummer in einem anderen System, etwa Lexware.
    external_ref = models.CharField(max_length=120, blank=True, default="")
    #: Sieht der Kunde sie im Kunden-Portal (`public/`)? Vorgabe an - gekauft ist gekauft.
    portal_visible = models.BooleanField(default=True)
    #: Die Rechnungen zur Leistung, als Nummern (`invoice_numbers`) - aus welchem System, weiss das
    #: Modul nicht; die Buchhaltung trägt die Auswahl im Formular bei (Platz `leistungen.service.invoices`).
    invoice_numbers = models.JSONField(default=list, blank=True)
    #: Das Projekt, zu dem die Leistung gehört - nur die Kennung, ohne Fremdschlüssel: die Leistungen
    #: kennen das Modul Projekte nicht. Gewählt wird es im Formular über den Platz
    #: `leistungen.service.project`, den die Projekte füllen; ein gelöschtes Projekt lässt die Kennung stehen.
    project_id = models.UUIDField(null=True, blank=True, db_index=True)
    #: Die Kennung in einem anderen System, aus dem die Leistung übernommen wurde (NocoDB:
    #: `Sales/<Id>`, `Abos/<Id>`) - gegen doppeltes Anlegen. Leer: hier angelegt.
    external_id = models.CharField(max_length=100, blank=True, default="", db_index=True)

    class Meta:
        ordering = ("-updated_at",)
        constraints = [
            models.UniqueConstraint(fields=("external_id",), condition=~models.Q(external_id=""),
                                    name="leistungen_service_external_id_unique"),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        self.price_net = _money(self.price_net, tr("Der Preis"))
        _choice(self.billing, BILLINGS, tr("Zahlungsart"))
        _choice(self.status, self.STATUSES, tr("Status"))
        if self.payment_status:
            _choice(self.payment_status, self.PAYMENT_STATUSES, tr("Zahlstatus"))
        self.invoice_numbers = invoice_numbers(self.invoice_numbers)
        self.project_id = project_id(self.project_id)
        if self.billing != INSTALLMENTS:
            self.installments = None
        if self.contact_id:
            Contact = Service._meta.get_field("contact").related_model
            owner = Contact.objects.filter(pk=self.contact_id).values_list("organization_id", flat=True).first()
            if owner is None or str(owner) != str(self.organization_id):
                raise DataRuleError(tr("Der Kontakt gehört zu einer anderen Organisation als die Leistung."))
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise DataRuleError(tr("Das Ende liegt vor dem Start."))
        # Je Unternehmen: ohne Angabe das der Organisation; bei getrennter Kartei muessen beide passen.
        if self.company_id is None:
            self.company_id = organization_company(self.organization_id)
        self.ensure_company()
        if not self._state.adding and self.pk:
            before = type(self).objects.filter(pk=self.pk).values_list("company_id", flat=True).first()
            if before is not None and str(before) != str(self.company_id):
                # Das Unternehmen wechselt nicht (wie bei der Organisation im CRM) - Nummer, Projekt
                # „Support“ und Abgleiche haengen daran.
                raise DataRuleError(tr("Das Unternehmen lässt sich nicht ändern."))
        if not organization_fits_company(self.organization_id, self.company_id):
            raise DataRuleError(tr("Diese Organisation gehört zu einem anderen Unternehmen."))
        return super().save(*args, **kwargs)
