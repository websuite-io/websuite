"""
Demo-Rechnungen fuer das Kunden-Portal: `manage.py erpnext_demo --organization <id>`.

Drei gebuchte Rechnungen im Zwischenspeicher der Buchhaltung - bezahlt, offen, ueberfaellig - und
ein Entwurf, den der Kunde nicht sieht. Ohne ERPNext: kein Kunde wird zugeordnet (`CustomerLink`),
damit der stuendliche Abgleich sie nicht anfasst; das PDF meldet dann „gerade nicht zu laden“.
Ein zweiter Lauf legt nichts doppelt an. Die Rechnungen gehoeren dem Unternehmen, das `--unternehmen`
nennt (Kurzzeichen, Name oder Kennung), sonst dem Eigentuemer der Organisation (Stufe 5).
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from core.backend.database.companies import named_company
from modules.crm.public import organization_summary

from ...models import Invoice

#: Nummer, Tage zurueck, Betrag, offen, Stand, docstatus.
DEMO = [
    ("DEMO-RE-2026-001", 60, "1190.00", "0.00", "Paid", 1),
    ("DEMO-RE-2026-002", 5, "476.00", "476.00", "Unpaid", 1),
    ("DEMO-RE-2026-003", 45, "238.00", "238.00", "Overdue", 1),
    ("DEMO-RE-2026-004", 1, "99.00", "99.00", "Draft", 0),
]


class Command(BaseCommand):
    help = "Legt Demo-Rechnungen einer Organisation an (Zwischenspeicher der Buchhaltung, ohne ERPNext)."

    def add_arguments(self, parser):
        parser.add_argument("--organization", required=True, help="Kennung der Organisation im CRM")
        parser.add_argument("--unternehmen", default="", help="Kurzzeichen, Name oder Kennung des Unternehmens")

    def handle(self, *args, **options):
        organization = organization_summary(options["organization"])
        if organization is None:
            raise CommandError(f"Keine Organisation {options['organization']!r}.")
        if options["unternehmen"]:
            company = named_company(options["unternehmen"])
            if company is None:
                raise CommandError(f"Kein Unternehmen {options['unternehmen']!r}.")
            company_id = company.pk
        else:
            company_id = organization["company_id"]
        today = timezone.localdate()
        created = 0
        for number, days, total, outstanding, status, docstatus in DEMO:
            _, new = Invoice.objects.get_or_create(name=number, defaults={
                "organization_id": organization["id"], "company_id": company_id, "customer": "Demo", "posting_date": today - timedelta(days=days),
                "due_date": today - timedelta(days=days) + timedelta(days=14), "grand_total": Decimal(total),
                "outstanding_amount": Decimal(outstanding), "status": status, "docstatus": docstatus, "currency": "EUR",
            })
            created += new
        self.stdout.write(self.style.SUCCESS(f"{created} Demo-Rechnung(en) für {organization['name']} angelegt."))
