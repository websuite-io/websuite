"""
CRM 0.7, Stufe 1: die Organisation fuehrt Status, Quelle, zustaendig, zuletzt kontaktiert und
Ansprechpartner. Die Werte kommen aus ihren Leads, nach derselben Regel wie zur Laufzeit
(`rollup.org_values`); eine Organisation ohne Lead steht auf „lead".
"""

from itertools import groupby

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from modules.crm.backend.rollup import org_values

FIELDS = ("status", "contact_id", "source", "assigned_to_id", "last_contacted_at")


def take_over(Organization, Lead, Contact) -> int:
    """Jede Organisation mit Leads bekommt deren Werte - mit den Modellen, die man ihr gibt
    (in der Migration aus `apps.get_model`). Ein Ansprechpartner nur, wenn der Kontakt zu ihr
    gehoert. Gibt zurueck, wie viele Organisationen Werte bekamen."""
    home = dict(Contact.objects.values_list("pk", "organization_id"))
    rows = Lead.objects.order_by("organization_id").values("organization_id", *FIELDS, "updated_at").iterator()
    changed = []
    for organization_id, leads in groupby(rows, key=lambda row: row["organization_id"]):
        values = org_values(leads)
        if values is None:
            continue
        if home.get(values["contact_id"]) != organization_id:
            values["contact_id"] = None
        org = Organization(pk=organization_id, **values)
        changed.append(org)
    for start in range(0, len(changed), 500):
        Organization.objects.bulk_update(changed[start:start + 500], FIELDS)
    return len(changed)


def forwards(apps, schema_editor):
    take_over(apps.get_model("crm", "Organization"), apps.get_model("crm", "Lead"), apps.get_model("crm", "Contact"))


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0009_spiegelung_zur_erweiterung'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='organization',
            name='assigned_to',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='organization',
            name='contact',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='crm.contact'),
        ),
        migrations.AddField(
            model_name='organization',
            name='last_contacted_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='organization',
            name='source',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
        migrations.AddField(
            model_name='organization',
            name='status',
            field=models.CharField(choices=[('lead', 'Lead'), ('quali_call', 'Quali-Call'), ('quali_call_followup', 'Quali-Call FollowUP'), ('mehrwert_call', 'Mehrwert-Call'), ('mehrwert_call_followup', 'Mehrwert-Call FollowUP'), ('closing_call', 'Closing-Call'), ('closing_call_followup', 'Closing-Call FollowUP'), ('kunde', 'Kunde'), ('unqualifiziert', 'Unqualifizierte'), ('gekuendigt', 'Gekündigt'), ('doppelt', 'Doppelt'), ('defekt', 'Defekt'), ('partner', 'Zulieferer/Geschäftspartner')], db_index=True, default='lead', max_length=30),
        ),
        # Zurueck geht ohne Umrechnen: die Felder verschwinden wieder, die Leads hatten ihre Werte nie verloren.
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
