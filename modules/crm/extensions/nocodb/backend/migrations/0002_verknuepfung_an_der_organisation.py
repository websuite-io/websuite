"""
Die gespiegelten Datensaetze haengen auch an der Organisation (CRM 0.7, vor dem Entfernen der
Leads): `ExternalLink.organization`, gefuellt aus dem Lead jeder Verknuepfung.
"""

import django.db.models.deletion
from django.db import migrations, models


def forwards(apps, schema_editor):
    ExternalLink = apps.get_model("crm_nocodb", "ExternalLink")
    Lead = apps.get_model("crm", "Lead")
    home = dict(Lead.objects.values_list("pk", "organization_id"))
    changed = []
    for link in ExternalLink.objects.filter(organization__isnull=True).only("pk", "lead_id"):
        link.organization_id = home.get(link.lead_id)
        changed.append(link)
    ExternalLink.objects.bulk_update(changed, ["organization"], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("crm_nocodb", "0001_initial"),
        ("crm", "0012_vor_dem_entfernen"),
    ]

    operations = [
        migrations.AddField(
            model_name="externallink",
            name="organization",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                                    related_name="external_links", to="crm.organization"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
