"""Jede Leistung traegt ein Unternehmen (Leistungen 0.2) - nach 0006 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("leistungen", "0006_unternehmen"),
    ]

    operations = [
        migrations.AlterField(
            model_name="service", name="company",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="core.company"),
        ),
    ]
