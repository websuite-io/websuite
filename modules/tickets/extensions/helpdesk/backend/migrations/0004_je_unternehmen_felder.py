"""Helpdesk je Unternehmen (Core 1.3.5, Stufe 6) - erst die Bezuege, leer erlaubt; gefuellt in 0005."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("tickets_helpdesk", "0003_unternehmen"),
    ]

    operations = [
        migrations.AddField(
            model_name="customermapping", name="settings",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="customers",
                                    to="tickets_helpdesk.helpdesksettings"),
        ),
        migrations.AddField(
            model_name="outbox", name="settings",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="outbox",
                                    to="tickets_helpdesk.helpdesksettings"),
        ),
    ]
