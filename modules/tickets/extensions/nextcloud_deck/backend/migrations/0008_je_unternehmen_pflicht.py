"""Deck je Unternehmen (Core 1.3.5, Stufe 6) - Unternehmen und Konfiguration sind Pflicht, eindeutig je Konfiguration."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("tickets_nextcloud_deck", "0007_je_unternehmen_daten"),
    ]

    operations = [
        migrations.AlterModelOptions(name="decksettings", options={"ordering": ("pk",)}),
        migrations.AlterField(
            model_name="decksettings", name="company",
            field=models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="core.company"),
        ),
        migrations.AlterField(
            model_name="labelmapping", name="settings",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="labels",
                                    to="tickets_nextcloud_deck.decksettings"),
        ),
        migrations.AlterField(
            model_name="cardref", name="settings",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cards",
                                    to="tickets_nextcloud_deck.decksettings"),
        ),
        migrations.AlterField(
            model_name="outbox", name="settings",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="outbox",
                                    to="tickets_nextcloud_deck.decksettings"),
        ),
        migrations.AlterField(model_name="labelmapping", name="label_id", field=models.PositiveIntegerField()),
        migrations.AlterField(model_name="cardref", name="card_id", field=models.PositiveIntegerField()),
        migrations.AddConstraint(
            model_name="labelmapping",
            constraint=models.UniqueConstraint(fields=("settings", "label_id"), name="deck_label_per_settings"),
        ),
        migrations.AddConstraint(
            model_name="cardref",
            constraint=models.UniqueConstraint(fields=("settings", "card_id"), name="deck_card_per_settings"),
        ),
    ]
