"""
Was das Modul aus ERPNext kennt - die Wahrheit bleibt in ERPNext.

- `ErpSettings` (eine Zeile): welche Verbindung (leer: die des Moduls Frappe).
- `ErpCompany` (Buchhaltung 0.1.1, Core 1.3.5 Stufe 5): Unternehmen der WebSuite ↔ *Company* in
  ERPNext - je Unternehmen hoechstens eine, jede Company hoechstens einem Unternehmen. Ohne jede
  Zuordnung gehoert alles dem ersten Unternehmen (wie vor Stufe 5).
- `CustomerLink`: Organisation im CRM ↔ *Customer* in ERPNext (dessen `name`). Eine Organisation
  hat hoechstens einen Kunden; zugeordnet von Hand, nach Namen vorgeschlagen oder neu angelegt. Ein
  Customer ist in ERPNext nicht an eine Company gebunden - getrennt wird ueber die Rechnungen.
- `Invoice`: die Rechnungen der zugeordneten Kunden als Zwischenspeicher - stuendlich und beim
  Oeffnen der Organisation neu geholt, damit Listen schnell sind und ERPNext kurz weg sein darf. Jede
  traegt das Unternehmen ihrer Company (`company`) und den Namen der Company (`erp_company`).
"""

from django.db import models

from core.backend.database.models import CompanyOwned


class ErpSettings(models.Model):
    connection_id = models.CharField(max_length=36, blank=True, default="")
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")

    @classmethod
    def load(cls) -> "ErpSettings":
        return cls.objects.get_or_create(pk=1)[0]


class ErpCompany(models.Model):
    """Welche Company in ERPNext zu einem Unternehmen der WebSuite gehoert - eingestellt von Admins."""

    company = models.OneToOneField("core.Company", on_delete=models.CASCADE, related_name="+")
    #: Der `name` der Company in ERPNext (meist ihr Name, etwa „BIT-TAG GmbH“).
    erp_company = models.CharField(max_length=140, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


class CustomerLink(models.Model):
    organization = models.OneToOneField("crm.Organization", on_delete=models.CASCADE, related_name="+")
    customer = models.CharField(max_length=140, unique=True)
    customer_title = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class Invoice(CompanyOwned):
    """Eine *Sales Invoice* aus ERPNext - nur gelesen. `company`: das Unternehmen ihrer Company."""

    name = models.CharField(max_length=140, unique=True)
    organization = models.ForeignKey("crm.Organization", on_delete=models.CASCADE, related_name="+")
    customer = models.CharField(max_length=140)
    #: Die Company in ERPNext, aus der sie stammt - leer bei Demo-Rechnungen ohne ERPNext.
    erp_company = models.CharField(max_length=140, blank=True, default="")
    posting_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    outstanding_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    currency = models.CharField(max_length=10, blank=True, default="EUR")
    #: Wie ERPNext ihn nennt: Draft, Unpaid, Paid, Overdue, Partly Paid, Cancelled, Return …
    status = models.CharField(max_length=40, blank=True, default="")
    #: 0 Entwurf, 1 gebucht, 2 storniert.
    docstatus = models.PositiveSmallIntegerField(default=0)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-posting_date", "-name")
