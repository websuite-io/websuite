"""
Helpdesk je Unternehmen (Core 1.3.5, Stufe 6) - die vorhandene Konfiguration bekommt bei leerem
Unternehmen das erste, und Kunden und Warteschlange gehoeren ihr. Ohne Konfiguration gehoeren sie
niemandem und fallen weg (sie entstehen nur mit einer).
"""

from django.db import migrations


def forwards(apps, schema_editor):
    Settings = apps.get_model("tickets_helpdesk", "HelpdeskSettings")
    Company = apps.get_model("core", "Company")
    first = Company.objects.order_by("position", "created_at").first()
    if first is not None:
        Settings.objects.filter(company__isnull=True).update(company=first)
    seen = set()
    for row in Settings.objects.order_by("pk"):
        if row.company_id is None or row.company_id in seen:
            row.delete()
        else:
            seen.add(row.company_id)
    keep = Settings.objects.order_by("pk").first()
    for name in ("CustomerMapping", "Outbox"):
        model = apps.get_model("tickets_helpdesk", name)
        if keep is None:
            model.objects.all().delete()
        else:
            model.objects.filter(settings__isnull=True).update(settings=keep)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_customrecord_company_required"),
        ("tickets_helpdesk", "0004_je_unternehmen_felder"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
