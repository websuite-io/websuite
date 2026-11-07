"""
Ticketnummern nach dem ID-Schema (25.10.2026): `T{n}` bekommt die Organisation davor.

Bestehende Tickets behalten ihre Zahl - sie war über alle eindeutig, also ist sie es auch je
Organisation. Aus `T2` an der Organisation `O3305` wird `O3305T2`; ohne Organisation bleibt `T2`.
"""

from django.db import migrations, models


def prefix_existing(apps, schema_editor):
    Ticket = apps.get_model("tickets", "Ticket")
    Organization = apps.get_model("crm", "Organization")
    names = dict(Organization.objects.values_list("pk", "display_id"))
    for ticket in Ticket.objects.exclude(number=None).only("pk", "number", "organization_id"):
        parent = names.get(ticket.organization_id) or ""
        Ticket.objects.filter(pk=ticket.pk).update(parent=parent, display_id=f"{parent}T{ticket.number}")


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0007_formulare"),
        ("crm", "0009_spiegelung_zur_erweiterung"),
    ]

    operations = [
        migrations.AlterField(
            model_name="ticket",
            name="number",
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="ticket",
            name="parent",
            field=models.CharField(blank=True, default="", editable=False, max_length=60),
        ),
        migrations.AddField(
            model_name="ticket",
            name="display_id",
            field=models.CharField(blank=True, db_index=True, default="", editable=False, max_length=80),
        ),
        migrations.RunPython(prefix_existing, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="ticket",
            constraint=models.UniqueConstraint(condition=~models.Q(display_id=""), fields=("display_id",),
                                               name="tickets_display_id_unique"),
        ),
    ]
