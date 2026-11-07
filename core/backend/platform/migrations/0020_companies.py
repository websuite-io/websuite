"""
Mehrere Unternehmen (Core 1.3.5, Stufe 1).

Legt beim ersten Mal ein Unternehmen mit dem Namen des Produkts an - solange es nur eines gibt,
bleibt alles wie vorher. Jedes Konto des Teams wird Mitglied, und das Unternehmen gilt fuer alle
Konten des Teams (`groups = ["*"]`), auch fuer kuenftige. Portal-Konten (Kunden) nicht: sie gehoeren
ueber ihre Organisation dazu (Stufe 4). Die Datensaetze eigener Tabellen bekommen das erste
Unternehmen.
"""

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


def first_company(apps, schema_editor):
    from core.backend.database.companies import product_company

    Company = apps.get_model("core", "Company")
    CompanyMember = apps.get_model("core", "CompanyMember")
    CustomRecord = apps.get_model("core", "CustomRecord")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))

    company = Company.objects.order_by("position", "created_at").first()
    if company is None:
        name, short = product_company()
        company = Company.objects.create(name=name, short=short, groups=["*"], position=0)
    team = User.objects.filter(portal_account__isnull=True)
    CompanyMember.objects.bulk_create(
        [CompanyMember(user_id=pk, company_id=company.pk) for pk in team.values_list("pk", flat=True)],
        ignore_conflicts=True,
    )
    CustomRecord.objects.filter(company__isnull=True).update(company_id=company.pk)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0019_term_overrides'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Company',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=80)),
                ('short', models.CharField(max_length=6, unique=True)),
                ('logo', models.FileField(blank=True, default='', upload_to='companies/')),
                ('color', models.CharField(default='series-1', max_length=16)),
                ('portal_host', models.CharField(blank=True, default='', max_length=253)),
                ('mail_from', models.CharField(blank=True, default='', max_length=254)),
                ('groups', models.JSONField(blank=True, default=list)),
                ('position', models.PositiveIntegerField(default=0)),
                ('active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'ordering': ['position', 'name'],
            },
        ),
        migrations.CreateModel(
            name='CompanyMember',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('company', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='members', to='core.company')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='company_memberships', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('user', 'company'), name='core_company_member_once')],
            },
        ),
        migrations.AddField(
            model_name='customtable',
            name='per_company',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='customrecord',
            name='company',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='core.company'),
        ),
        migrations.RunPython(first_company, migrations.RunPython.noop),
        # `NOT NULL` erst in 0021 - in einer eigenen Transaktion (PostgreSQL: „pending trigger events“).
    ]
