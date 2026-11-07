"""
CRM 0.7, Stufe 2: die Organisation traegt die Merkmale anderer Module (`attributes`), etwa die
Kampagne des ersten Kontakts. Uebernommen aus ihren Leads nach derselben Regel wie zur Laufzeit
(`rollup.org_attributes`): je Schluessel der erste Wert, der gewinnende Lead zuerst.
"""

from itertools import groupby

from django.db import migrations, models

from modules.crm.backend.rollup import org_attributes


def take_over(Organization, Lead) -> int:
    """Jede Organisation, deren Leads Merkmale haben, bekommt sie. Gibt zurueck, wie viele."""
    rows = (Lead.objects.exclude(attributes={}).order_by("organization_id")
            .values("organization_id", "status", "updated_at", "attributes").iterator())
    changed = []
    for organization_id, leads in groupby(rows, key=lambda row: row["organization_id"]):
        attributes = org_attributes(leads)
        if attributes:
            changed.append(Organization(pk=organization_id, attributes=attributes))
    for start in range(0, len(changed), 500):
        Organization.objects.bulk_update(changed[start:start + 500], ["attributes"])
    return len(changed)


def forwards(apps, schema_editor):
    take_over(apps.get_model("crm", "Organization"), apps.get_model("crm", "Lead"))


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0010_organisation_fuehrt_status'),
    ]

    operations = [
        migrations.AddField(
            model_name='organization',
            name='attributes',
            field=models.JSONField(blank=True, default=dict),
        ),
        # Zurueck ohne Umrechnen: die Leads behalten ihre Merkmale.
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
