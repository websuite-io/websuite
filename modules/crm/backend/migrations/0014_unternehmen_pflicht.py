"""Jede Zeile des CRM traegt ein Unternehmen (CRM 0.8) - nach 0013 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


def company_field():
    return models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="core.company")


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0013_unternehmen"),
    ]

    operations = [
        migrations.AlterField(model_name="organization", name="company", field=company_field()),
        migrations.AlterField(model_name="contact", name="company", field=company_field()),
        migrations.AlterField(model_name="lead", name="company", field=company_field()),
        migrations.AlterField(model_name="activity", name="company", field=company_field()),
    ]
