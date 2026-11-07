"""
Mehrere Unternehmen bei den Tickets (Ticket 0.4, Core 1.3.5 Stufe 3).

`company` an Ticket und Formular: ein Ticket gehoert dem Unternehmen seiner Organisation, sonst
(und jedes Formular) dem ersten. Verlauf und Anhaenge folgen dem Ticket und brauchen kein Feld.

`NOT NULL` erst in 0010 - in einer eigenen Transaktion (PostgreSQL: „pending trigger events“).
"""

import django.db.models.deletion
from django.db import migrations, models


def fill(apps, schema_editor):
    from core.backend.database.companies import product_company

    Company = apps.get_model("core", "Company")
    company = Company.objects.order_by("position", "created_at").first()
    if company is None:
        name, short = product_company()
        company = Company.objects.create(name=name, short=short, groups=["*"], position=0)
    Ticket = apps.get_model("tickets", "Ticket")
    Organization = apps.get_model("crm", "Organization")
    for org_pk, owner in Organization.objects.values_list("pk", "company_id"):
        if owner:
            Ticket.objects.filter(company__isnull=True, organization_id=org_pk).update(company_id=owner)
    Ticket.objects.filter(company__isnull=True).update(company_id=company.pk)
    apps.get_model("tickets", "TicketForm").objects.filter(company__isnull=True).update(company_id=company.pk)


def company_field():
    return models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                             to="core.company")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("crm", "0014_unternehmen_pflicht"),
        ("tickets", "0008_nummer_mit_parent"),
    ]

    operations = [
        migrations.AddField(model_name="ticket", name="company", field=company_field()),
        migrations.AddField(model_name="ticketform", name="company", field=company_field()),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
