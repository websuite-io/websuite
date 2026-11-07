"""
CRM 0.7, vor dem Entfernen der Leads:

- `LeadAlias`: jede Lead-Kennung mit ihrer Organisation - damit alte Verweise aufgeloest werden,
  wenn es das Lead-Modell nicht mehr gibt.
- `Organization.external_data`: die NocoDB-Zeilen ihrer Leads als `{"rows": [...]}`, die des
  gewinnenden Leads zuerst (`rollup.org_external_data`).
- Abweichende Merkmale: was ein Lead anders hat als seine Organisation, steht unter
  `attributes["merged"]` (`rollup.deviating`). Was an der Organisation steht, bleibt.
"""

from itertools import groupby

import django.db.models.deletion
from django.db import migrations, models

from modules.crm.backend.rollup import MERGED, deviating, org_external_data


def aliases(Lead, LeadAlias) -> int:
    rows = [LeadAlias(lead_id=pk, organization_id=org) for pk, org in Lead.objects.values_list("pk", "organization_id")]
    LeadAlias.objects.bulk_create(rows, batch_size=500, ignore_conflicts=True)
    return len(rows)


def external_data(Organization, Lead) -> int:
    rows = (Lead.objects.exclude(external_data={}).order_by("organization_id")
            .values("organization_id", "status", "updated_at", "external_data").iterator())
    changed = [Organization(pk=org, external_data=org_external_data(leads))
               for org, leads in groupby(rows, key=lambda row: row["organization_id"])]
    Organization.objects.bulk_update(changed, ["external_data"], batch_size=500)
    return len(changed)


def merged(Organization, Lead) -> int:
    current = dict(Organization.objects.exclude(attributes={}).values_list("pk", "attributes"))
    rows = (Lead.objects.exclude(attributes={}).order_by("organization_id")
            .values("organization_id", "status", "updated_at", "attributes").iterator())
    changed = []
    for org, leads in groupby(rows, key=lambda row: row["organization_id"]):
        attributes = dict(current.get(org) or {})
        other = deviating(leads, attributes)
        if other:
            attributes[MERGED] = other
            changed.append(Organization(pk=org, attributes=attributes))
    Organization.objects.bulk_update(changed, ["attributes"], batch_size=500)
    return len(changed)


def forwards(apps, schema_editor):
    Organization, Lead = apps.get_model("crm", "Organization"), apps.get_model("crm", "Lead")
    aliases(Lead, apps.get_model("crm", "LeadAlias"))
    external_data(Organization, Lead)
    merged(Organization, Lead)


def backwards(apps, schema_editor):
    # Die Leads behalten alles; nur `merged` verschwindet wieder aus den Merkmalen.
    Organization = apps.get_model("crm", "Organization")
    for org in Organization.objects.filter(attributes__has_key=MERGED):
        org.attributes.pop(MERGED, None)
        Organization.objects.filter(pk=org.pk).update(attributes=org.attributes)


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0011_organisation_merkmale'),
    ]

    operations = [
        migrations.AddField(
            model_name='organization',
            name='external_data',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.CreateModel(
            name='LeadAlias',
            fields=[
                ('lead_id', models.UUIDField(primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('organization', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lead_aliases', to='crm.organization')),
            ],
        ),
        migrations.RunPython(forwards, backwards),
    ]
