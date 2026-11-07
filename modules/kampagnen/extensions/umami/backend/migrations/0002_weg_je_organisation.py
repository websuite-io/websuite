"""
Der Weg ueber die Seiten haengt an der Organisation (CRM 0.7, vor dem Entfernen der Leads): je
Organisation eine Zeile mit den Besucher-Kennungen, Schritten und Fehlern aller ihrer Leads - doppelte
Schritte einmal, `fetched_at` der aelteste Stand (so holt der naechste Aufruf frisch, wenn einer alt
war). `lead` wird leer und bleibt als Spalte bis CRM 0.8.
"""

import django.db.models.deletion
from django.db import migrations, models

KEY = ("at", "site", "path", "kind", "name", "visit")


def forwards(apps, schema_editor):
    LeadJourney = apps.get_model("kampagnen_umami", "LeadJourney")
    Lead = apps.get_model("crm", "Lead")
    home = dict(Lead.objects.values_list("pk", "organization_id"))
    groups: dict = {}
    for row in LeadJourney.objects.filter(organization__isnull=True).order_by("-fetched_at"):
        org = home.get(row.lead_id)
        if org is None:
            row.delete()
            continue
        groups.setdefault(org, []).append(row)
    for org, rows in groups.items():
        keep, rest = rows[0], rows[1:]
        events, visitors, errors = {}, set(), []
        for row in rows:
            for event in row.events or []:
                events.setdefault(tuple(event.get(name) for name in KEY), event)
            visitors.update(row.visitor_ids or [])
            errors += [error for error in row.errors or [] if error not in errors]
        LeadJourney.objects.filter(pk__in=[row.pk for row in rest]).delete()
        keep.organization_id = org
        keep.lead_id = None
        keep.visitor_ids = sorted(visitors)
        keep.events = sorted(events.values(), key=lambda event: event.get("at") or "")
        keep.errors = errors
        keep.fetched_at = min(row.fetched_at for row in rows)
        keep.save()


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen_umami", "0001_initial"),
        ("crm", "0012_vor_dem_entfernen"),
    ]

    operations = [
        migrations.AlterField(
            model_name="leadjourney",
            name="lead",
            field=models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                                       related_name="+", to="crm.lead"),
        ),
        migrations.AddField(
            model_name="leadjourney",
            name="organization",
            field=models.OneToOneField(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="+",
                                       to="crm.organization"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
