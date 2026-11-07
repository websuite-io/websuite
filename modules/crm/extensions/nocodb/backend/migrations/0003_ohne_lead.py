"""
CRM 0.9: die Verknuepfung gespiegelter Datensaetze haengt nur noch an der Organisation, dazu die Person
(`contact`, der Kontakt des Leads - die Zeile der Personentabelle). Ein Datensatz je Organisation: hingen
zwei Leads derselben Organisation am selben Datensatz, bleibt eine Verknuepfung (die mit Person zuerst).

Laeuft vor dem Entfernen der Leads (`run_before`), weil es die Tabelle noch liest.
"""

import django.db.models.deletion
from django.db import migrations, models


def forwards(apps, schema_editor):
    ExternalLink = apps.get_model("crm_nocodb", "ExternalLink")
    Lead = apps.get_model("crm", "Lead")
    leads = {pk: (org, contact) for pk, org, contact in Lead.objects.values_list("pk", "organization_id", "contact_id")}
    seen, gone, changed = set(), [], []
    for link in ExternalLink.objects.order_by("pk").only("pk", "record_id", "lead_id", "organization_id"):
        org, contact = leads.get(link.lead_id, (None, None))
        link.organization_id = link.organization_id or org
        link.contact_id = contact
        changed.append(link)
    # Die mit Person zuerst, dann die aeltesten.
    changed.sort(key=lambda link: (link.contact_id is None, link.pk))
    for link in changed:
        key = (link.record_id, link.organization_id)
        if link.organization_id is None or key in seen:
            gone.append(link.pk)
        else:
            seen.add(key)
    keep = [link for link in changed if link.pk not in set(gone)]
    ExternalLink.objects.filter(pk__in=gone).delete()
    ExternalLink.objects.bulk_update(keep, ["organization", "contact"], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("crm_nocodb", "0002_verknuepfung_an_der_organisation"),
        ("crm", "0018_kontakt_sprache"),
    ]
    run_before = [
        ("crm", "0019_lead_entfernen"),
    ]

    operations = [
        migrations.AddField(
            model_name="externallink",
            name="contact",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="+", to="crm.contact"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name="externallink", name="crm_external_link_unique"),
        migrations.RemoveField(model_name="externallink", name="lead"),
        migrations.AlterField(
            model_name="externallink",
            name="organization",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="external_links",
                                    to="crm.organization"),
        ),
        migrations.AddConstraint(
            model_name="externallink",
            constraint=models.UniqueConstraint(fields=("record", "organization"), name="crm_external_link_org"),
        ),
    ]
