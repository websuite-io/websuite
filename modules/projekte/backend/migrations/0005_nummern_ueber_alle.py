"""
Nummern Stufe 2 (CRM 0.7): `PR{n}` zaehlt ueber alle Projekte (Zaehler `ProjectCounter`), nicht mehr
je Organisation - die Pruefung „je Organisation eindeutig“ faellt weg. Dazu das Produkt
(`product_id`) und das Projekt „Support“ (`support`, hoechstens eines je Organisation).

Bestehende Kennungen bleiben, bis `projekte_nummern_umstellen` sie einmal umstellt.
"""

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0011_organisation_merkmale'),
        ('projekte', '0004_ticketlink_zur_erweiterung'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ProjectCounter',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('value', models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.RemoveConstraint(
            model_name='project',
            name='projekte_number_unique',
        ),
        migrations.AddField(
            model_name='project',
            name='product_id',
            field=models.UUIDField(blank=True, db_index=True, null=True),
        ),
        migrations.AddField(
            model_name='project',
            name='support',
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.AlterField(
            model_name='project',
            name='number',
            field=models.PositiveIntegerField(blank=True, db_index=True, null=True),
        ),
        migrations.AddConstraint(
            model_name='project',
            constraint=models.UniqueConstraint(condition=models.Q(('support', True)), fields=('organization',), name='projekte_support_unique'),
        ),
    ]
