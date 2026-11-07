"""
„Antworten für Kunden“ je Unternehmen (Core 1.3.5, Stufe 4). Der bisherige Text gehoert dem ersten
Unternehmen - solange es nur eines gibt, aendert sich nichts.
"""

import django.db.models.deletion
from django.db import migrations, models


def move(apps, schema_editor):
    PortalKiSettings = apps.get_model("kundenportal_ki", "PortalKiSettings")
    PortalKnowledge = apps.get_model("kundenportal_ki", "PortalKnowledge")
    Company = apps.get_model("core", "Company")
    settings = PortalKiSettings.objects.filter(pk=1).first()
    if settings is None or not (settings.knowledge or "").strip():
        return
    company = Company.objects.order_by("position", "created_at").first()
    if company is not None:
        PortalKnowledge.objects.update_or_create(company_id=company.pk, defaults={"knowledge": settings.knowledge})


class Migration(migrations.Migration):

    dependencies = [
        ('kundenportal_ki', '0001_initial'),
        ('core', '0023_portal_company_required'),
    ]

    operations = [
        migrations.CreateModel(
            name='PortalKnowledge',
            fields=[
                ('company', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True,
                                                 related_name='+', serialize=False, to='core.company')),
                ('knowledge', models.TextField(blank=True, default='')),
            ],
        ),
        migrations.RunPython(move, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='portalkisettings',
            name='knowledge',
        ),
    ]
