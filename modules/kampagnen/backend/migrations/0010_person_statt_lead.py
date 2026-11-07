"""
CRM 0.9: die Herkunft zeigt auf die Person, die schrieb (`contact`), statt auf den Lead - gefuellt aus
dem Kontakt des Leads. Die Organisation steht seit `0007` an jeder Herkunft. Laeuft vor dem Entfernen
der Leads (`run_before`), weil es die Tabelle noch liest.
"""

import django.db.models.deletion
from django.db import migrations, models


def forwards(apps, schema_editor):
    Attribution, Lead = apps.get_model("kampagnen", "Attribution"), apps.get_model("crm", "Lead")
    person = {pk: (org, contact) for pk, org, contact in Lead.objects.exclude(contact__isnull=True)
              .values_list("pk", "organization_id", "contact_id")}
    changed = []
    for row in Attribution.objects.exclude(lead__isnull=True).only("pk", "lead_id", "organization_id"):
        org, contact = person.get(row.lead_id, (None, None))
        if contact is not None and org == row.organization_id:
            row.contact_id = contact
            changed.append(row)
    Attribution.objects.bulk_update(changed, ["contact"], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen", "0009_unternehmen_pflicht"),
        ("crm", "0018_kontakt_sprache"),
    ]
    run_before = [
        ("crm", "0019_lead_entfernen"),
    ]

    operations = [
        migrations.AddField(
            model_name="attribution",
            name="contact",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to="crm.contact"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RemoveField(model_name="attribution", name="lead"),
    ]
