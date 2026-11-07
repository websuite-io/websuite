"""
Mehrere Unternehmen in der Buchhaltung (Buchhaltung 0.1.1, Core 1.3.5 Stufe 5).

- `ErpCompany`: Unternehmen der WebSuite ↔ Company in ERPNext. Die bisherige Firma der Einstellungen
  (`ErpSettings.company`) wird die Company des ersten Unternehmens; das Feld entfaellt.
- `Invoice.company` (das Unternehmen) und `Invoice.erp_company` (die Company in ERPNext): vorhandene
  Rechnungen gehoeren dem ersten Unternehmen - wie bisher, als es nur eine Company gab.

`NOT NULL` erst in 0004 - in einer eigenen Transaktion (PostgreSQL: „pending trigger events“).
"""

import django.db.models.deletion
from django.db import migrations, models


def forwards(apps, schema_editor):
    from core.backend.database.companies import product_company

    Company = apps.get_model("core", "Company")
    first = Company.objects.order_by("position", "created_at").first()
    if first is None:
        name, short = product_company()
        first = Company.objects.create(name=name, short=short, groups=["*"], position=0)
    ErpSettings = apps.get_model("erpnext", "ErpSettings")
    ErpCompany = apps.get_model("erpnext", "ErpCompany")
    Invoice = apps.get_model("erpnext", "Invoice")
    settings = ErpSettings.objects.filter(pk=1).first()
    name = (settings.company or "").strip() if settings is not None else ""
    if name and not ErpCompany.objects.exists():
        ErpCompany.objects.create(company_id=first.pk, erp_company=name)
    Invoice.objects.filter(company__isnull=True).update(company_id=first.pk, erp_company=name)


def backwards(apps, schema_editor):
    ErpSettings = apps.get_model("erpnext", "ErpSettings")
    ErpCompany = apps.get_model("erpnext", "ErpCompany")
    Company = apps.get_model("core", "Company")
    first = Company.objects.order_by("position", "created_at").first()
    link = ErpCompany.objects.filter(company_id=first.pk).first() if first is not None else None
    if link is not None:
        ErpSettings.objects.update_or_create(pk=1, defaults={"company": link.erp_company})


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0024_portal_code_login"),
        ("erpnext", "0002_connection_frappe"),
    ]

    operations = [
        migrations.CreateModel(
            name="ErpCompany",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("erp_company", models.CharField(max_length=140, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("company", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="+",
                                                 to="core.company")),
            ],
        ),
        migrations.AddField(
            model_name="invoice", name="company",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                                    to="core.company"),
        ),
        migrations.AddField(
            model_name="invoice", name="erp_company",
            field=models.CharField(blank=True, default="", max_length=140),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.RemoveField(model_name="erpsettings", name="company"),
    ]
