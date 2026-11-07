"""Helpdesk je Unternehmen (Core 1.3.5, Stufe 6) - Unternehmen und Konfiguration sind Pflicht, Kunden eindeutig je Konfiguration."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("tickets_helpdesk", "0005_je_unternehmen_daten"),
    ]

    operations = [
        migrations.AlterModelOptions(name="helpdesksettings", options={"ordering": ("pk",)}),
        migrations.AlterField(
            model_name="helpdesksettings", name="company",
            field=models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="core.company"),
        ),
        migrations.AlterField(
            model_name="customermapping", name="settings",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="customers",
                                    to="tickets_helpdesk.helpdesksettings"),
        ),
        migrations.AlterField(
            model_name="outbox", name="settings",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="outbox",
                                    to="tickets_helpdesk.helpdesksettings"),
        ),
        migrations.AlterField(model_name="customermapping", name="customer", field=models.CharField(max_length=140)),
        migrations.AddConstraint(
            model_name="customermapping",
            constraint=models.UniqueConstraint(fields=("settings", "customer"), name="helpdesk_customer_per_settings"),
        ),
    ]
