"""Schritt 2: `organization` aus dem Lead jeder Einsendung fuellen."""

from django.db import migrations


def forwards(apps, schema_editor):
    Attribution = apps.get_model("kampagnen", "Attribution")
    Lead = apps.get_model("crm", "Lead")
    home = dict(Lead.objects.values_list("pk", "organization_id"))
    changed = []
    for row in Attribution.objects.filter(organization__isnull=True).only("pk", "lead_id"):
        row.organization_id = home.get(row.lead_id)
        changed.append(row)
    Attribution.objects.bulk_update(changed, ["organization"], batch_size=500)
    # Ohne Lead keine Organisation - solche Zeilen gab es nicht (`lead` war Pflicht, mit Kaskade).
    Attribution.objects.filter(organization__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen", "0005_herkunft_an_der_organisation"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
