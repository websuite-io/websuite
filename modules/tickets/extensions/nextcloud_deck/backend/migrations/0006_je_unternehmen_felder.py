"""Deck je Unternehmen (Core 1.3.5, Stufe 6) - erst die Bezuege, leer erlaubt; gefuellt in 0007."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("tickets_nextcloud_deck", "0005_unternehmen"),
    ]

    operations = [
        migrations.AddField(
            model_name="labelmapping", name="settings",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="labels",
                                    to="tickets_nextcloud_deck.decksettings"),
        ),
        migrations.AddField(
            model_name="cardref", name="settings",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="cards",
                                    to="tickets_nextcloud_deck.decksettings"),
        ),
        migrations.AddField(
            model_name="outbox", name="settings",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="outbox",
                                    to="tickets_nextcloud_deck.decksettings"),
        ),
    ]
