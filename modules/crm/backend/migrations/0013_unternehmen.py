"""
Mehrere Unternehmen im CRM (CRM 0.8, Core 1.3.5 Stufe 2).

- `company` an Organisation, Kontakt, Lead und Chronik - alle vorhandenen Zeilen gehoeren dem ersten
  Unternehmen (eine Anweisung je Tabelle, auch bei Tausenden Zeilen flott). Der Stand der
  Organisationen bleibt, wo er ist: an der Organisation, als Stand ihres Eigentuemers.
- `OrganizationState`: der Stand in anderen Unternehmen (gemeinsame Kundenkartei) - anfangs leer.
- `CrmSettings`: die Kundenkartei gemeinsam (Vorgabe) oder getrennt.

`NOT NULL` erst in 0014 - in einer eigenen Transaktion (PostgreSQL: „pending trigger events“).
"""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def first_company(apps, schema_editor):
    from core.backend.database.companies import product_company

    Company = apps.get_model("core", "Company")
    company = Company.objects.order_by("position", "created_at").first()
    if company is None:
        name, short = product_company()
        company = Company.objects.create(name=name, short=short, groups=["*"], position=0)
    for name in ("Organization", "Contact", "Lead", "Activity"):
        apps.get_model("crm", name).objects.filter(company__isnull=True).update(company_id=company.pk)


def company_field():
    return models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                             to="core.company")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("crm", "0012_vor_dem_entfernen"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(model_name="organization", name="company", field=company_field()),
        migrations.AddField(model_name="contact", name="company", field=company_field()),
        migrations.AddField(model_name="lead", name="company", field=company_field()),
        migrations.AddField(model_name="activity", name="company", field=company_field()),
        migrations.CreateModel(
            name="CrmSettings",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("customer_file", models.CharField(choices=[("shared", "gemeinsam"), ("separate", "getrennt")],
                                                   default="shared", max_length=10)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="OrganizationState",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(choices=[
                    ("lead", "Lead"), ("quali_call", "Quali-Call"), ("quali_call_followup", "Quali-Call FollowUP"),
                    ("mehrwert_call", "Mehrwert-Call"), ("mehrwert_call_followup", "Mehrwert-Call FollowUP"),
                    ("closing_call", "Closing-Call"), ("closing_call_followup", "Closing-Call FollowUP"),
                    ("kunde", "Kunde"), ("unqualifiziert", "Unqualifizierte"), ("gekuendigt", "Gekündigt"),
                    ("doppelt", "Doppelt"), ("defekt", "Defekt"), ("partner", "Zulieferer/Geschäftspartner"),
                ], default="lead", max_length=30)),
                ("source", models.CharField(blank=True, default="", max_length=100)),
                ("last_contacted_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("assigned_to", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                                  related_name="+", to=settings.AUTH_USER_MODEL)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+",
                                              to="core.company")),
                ("contact", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                              related_name="+", to="crm.contact")),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="states",
                                                   to="crm.organization")),
            ],
            options={
                "constraints": [models.UniqueConstraint(fields=("organization", "company"), name="crm_state_once")],
            },
        ),
        migrations.RunPython(first_company, migrations.RunPython.noop),
    ]
