"""Den ersten Kontakt vorhandener Leads in `crm.Lead.attributes` schreiben (Lead-Liste, Kampagnen 0.4)."""

from django.db import migrations

FIELDS = ("utm_source", "utm_medium", "utm_campaign")


def forwards(apps, schema_editor):
    Attribution = apps.get_model("kampagnen", "Attribution")
    Lead = apps.get_model("crm", "Lead")
    done = set()
    for row in Attribution.objects.order_by("created_at"):
        if row.lead_id in done:
            continue
        done.add(row.lead_id)
        lead = Lead.objects.filter(pk=row.lead_id).first()
        if lead is None:
            continue
        attributes = dict(lead.attributes or {})
        for name in FIELDS:
            value = getattr(row, name)
            if value:
                attributes[f"kampagnen.{name}"] = value
        Lead.objects.filter(pk=lead.pk).update(attributes=attributes)


class Migration(migrations.Migration):
    dependencies = [
        ("kampagnen", "0002_leadjourney"),
        ("crm", "0007_lead_attributes"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
