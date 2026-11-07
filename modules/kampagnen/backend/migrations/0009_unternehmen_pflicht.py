"""Jedes Formular und jede Herkunft traegt ein Unternehmen (Kampagnen 0.5) - nach 0008 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


def company_field():
    return models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="core.company")


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen", "0008_unternehmen"),
    ]

    operations = [
        migrations.AlterField(model_name="formhook", name="company", field=company_field()),
        migrations.AlterField(model_name="attribution", name="company", field=company_field()),
    ]
