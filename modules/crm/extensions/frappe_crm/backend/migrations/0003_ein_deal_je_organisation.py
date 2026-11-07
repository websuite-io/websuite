"""
CRM 0.9: ein Deal je Organisation statt einer je Lead.

Je Organisation bleibt der Deal, der zuletzt geschickt wurde (`pushed_updated_at`), und gehoert jetzt
ihr (`kind="deal"`, `record_id` = Organisation). Die Deals ihrer uebrigen Leads loescht die
Warteschlange drueben (`Outbox`, `kind="lead"`, `deleted`); was fuer Leads noch zu schicken war, geht
als Deal ihrer Organisation. Die Organisation eines Leads kommt aus dem Lead, sonst aus `LeadAlias`.

Laeuft vor dem Entfernen der Leads (`run_before`), weil es die Tabelle noch liest.
"""

from django.db import migrations, models


def forwards(apps, schema_editor):
    RecordRef, Outbox = apps.get_model("crm_frappe_crm", "RecordRef"), apps.get_model("crm_frappe_crm", "Outbox")
    Lead, LeadAlias = apps.get_model("crm", "Lead"), apps.get_model("crm", "LeadAlias")
    home = dict(LeadAlias.objects.values_list("lead_id", "organization_id"))
    home.update(Lead.objects.values_list("pk", "organization_id"))
    kept = {}
    for ref in RecordRef.objects.filter(kind="lead").order_by("-pushed_updated_at", "pk"):
        org = home.get(ref.record_id)
        if org is not None and org not in kept and not RecordRef.objects.filter(kind="deal", record_id=org).exists():
            kept[org] = ref.pk
            RecordRef.objects.filter(pk=ref.pk).update(kind="deal", record_id=org)
        else:
            Outbox.objects.update_or_create(kind="lead", record_id=ref.record_id,
                                            defaults={"deleted": True, "attempts": 0, "last_error": ""})
    for item in Outbox.objects.filter(kind="lead", deleted=False):
        org = home.get(item.record_id)
        item.delete()
        if org is not None:
            Outbox.objects.update_or_create(kind="deal", record_id=org,
                                            defaults={"deleted": False, "attempts": 0, "last_error": ""})
    Settings = apps.get_model("crm_frappe_crm", "FrappeCrmSettings")
    for settings in Settings.objects.all():
        until = dict(settings.pushed_until or {})
        if "lead" in until:
            # Die Deals aller Organisationen einmal schicken - die meisten gibt es drueben schon (Ref oben).
            until.pop("lead")
            Settings.objects.filter(pk=settings.pk).update(pushed_until=until)


KINDS = [('organization', 'Organisation'), ('contact', 'Kontakt'), ('deal', 'Deal'), ('activity', 'Aktivität'),
         ('lead', 'Lead (alt)')]


class Migration(migrations.Migration):

    dependencies = [
        ('crm_frappe_crm', '0002_alter_outbox_kind_alter_recordref_kind'),
        ('crm', '0018_kontakt_sprache'),
    ]
    run_before = [
        ('crm', '0019_lead_entfernen'),
    ]

    operations = [
        migrations.AlterField(model_name='outbox', name='kind', field=models.CharField(choices=KINDS, max_length=20)),
        migrations.AlterField(model_name='recordref', name='kind', field=models.CharField(choices=KINDS, max_length=20)),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
