"""Jede Rechnung im Zwischenspeicher traegt ein Unternehmen (Buchhaltung 0.1.1) - nach 0003 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("erpnext", "0003_unternehmen"),
    ]

    operations = [
        migrations.AlterField(
            model_name="invoice", name="company",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="core.company"),
        ),
    ]
