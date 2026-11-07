"""
Mehrere Unternehmen, Stufe 4 (Core 1.3.5): jedes Portal-Konto gehoert einem Unternehmen.

Vorhandene Zugaenge bekommen das erste (Standard-)Unternehmen - solange es nur eines gibt, aendert
sich nichts. Ein Modul, das es genauer weiss (das Kunden-Portal: das Unternehmen der Organisation),
korrigiert es in seiner eigenen Migration. Das Logo eines Unternehmens ist ab jetzt ein Dateiname im
Datenordner (`portal_brand.py`), keine Datei unter `MEDIA_ROOT` - hochgeladen hatte noch niemand eines.
"""

import django.db.models.deletion
from django.db import migrations, models


def fill(apps, schema_editor):
    from core.backend.database.companies import product_company

    Company = apps.get_model("core", "Company")
    PortalAccount = apps.get_model("core", "PortalAccount")
    if not PortalAccount.objects.exists():
        return
    company = Company.objects.order_by("position", "created_at").first()
    if company is None:
        name, short = product_company()
        company = Company.objects.create(name=name, short=short, groups=["*"], position=0)
    PortalAccount.objects.filter(company__isnull=True).update(company_id=company.pk)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0021_customrecord_company_required'),
    ]

    operations = [
        migrations.AddField(
            model_name='portalaccount',
            name='company',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT,
                                    related_name='portal_accounts', to='core.company'),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='company',
            name='logo',
            field=models.CharField(blank=True, default='', max_length=120),
        ),
    ]
