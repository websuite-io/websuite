"""
Mehrere Unternehmen bei den Leistungen (Leistungen 0.2, Core 1.3.5 Stufe 3).

`company` an der Leistung: sie gehoert dem Unternehmen ihrer Organisation, sonst dem ersten. Der
Katalog (Produkte) bleibt gemeinsam.

`NOT NULL` erst in 0007 - in einer eigenen Transaktion (PostgreSQL: „pending trigger events“).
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
    Service = apps.get_model("leistungen", "Service")
    Organization = apps.get_model("crm", "Organization")
    for org_pk, owner in Organization.objects.values_list("pk", "company_id"):
        if owner:
            Service.objects.filter(company__isnull=True, organization_id=org_pk).update(company_id=owner)
    Service.objects.filter(company__isnull=True).update(company_id=company.pk)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("crm", "0014_unternehmen_pflicht"),
        ("leistungen", "0005_external_id_eindeutig"),
    ]

    operations = [
        migrations.AddField(
            model_name="service", name="company",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                                    to="core.company"),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
