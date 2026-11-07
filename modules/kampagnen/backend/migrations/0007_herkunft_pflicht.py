"""Schritt 3: `organization` ist Pflicht; `lead` darf leer werden und wird es, wenn der Lead geht."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen", "0006_herkunft_fuellen"),
    ]

    operations = [
        migrations.AlterField(
            model_name="attribution",
            name="organization",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+",
                                    to="crm.organization"),
        ),
        migrations.AlterField(
            model_name="attribution",
            name="lead",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to="crm.lead"),
        ),
    ]
