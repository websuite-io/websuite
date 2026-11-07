"""Der Abgleich gehoert einem Unternehmen (Core 1.3.5, Stufe 3) - leer: das erste."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("tickets_nextcloud_deck", "0004_anhaenge_im_kundenordner"),
    ]

    operations = [
        migrations.AddField(
            model_name="decksettings", name="company",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to="core.company"),
        ),
    ]
