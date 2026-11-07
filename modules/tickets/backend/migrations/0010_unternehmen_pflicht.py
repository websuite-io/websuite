"""Jedes Ticket und jedes Formular traegt ein Unternehmen (Ticket 0.4) - nach 0009 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


def company_field():
    return models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="core.company")


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0009_unternehmen"),
    ]

    operations = [
        migrations.AlterField(model_name="ticket", name="company", field=company_field()),
        migrations.AlterField(model_name="ticketform", name="company", field=company_field()),
    ]
