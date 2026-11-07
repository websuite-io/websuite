"""
Die gespiegelten NocoDB-Tabellen ziehen aus dem CRM in diese Erweiterung - nur im Zustand von Django.
Die Tabellen legten `crm.0003` und `crm.0004` an; sie bleiben mit allen Zeilen stehen.
"""

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('crm', '0009_spiegelung_zur_erweiterung'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='ExternalRecord',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('external_id', models.CharField(blank=True, db_index=True, default='', max_length=255)),
                        ('synced_at', models.DateTimeField(blank=True, null=True)),
                        ('table', models.CharField(max_length=100)),
                        ('title', models.CharField(blank=True, default='', max_length=300)),
                        ('data', models.JSONField(blank=True, default=dict)),
                        ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={
                        'db_table': 'crm_externalrecord',
                        'ordering': ['table', 'title'],
                    },
                ),
                migrations.CreateModel(
                    name='ExternalLink',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('external_id', models.CharField(blank=True, db_index=True, default='', max_length=255)),
                        ('synced_at', models.DateTimeField(blank=True, null=True)),
                        ('lead', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='external_links', to='crm.lead')),
                        ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
                        ('record', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='links', to='crm_nocodb.externalrecord')),
                    ],
                    options={
                        'db_table': 'crm_externallink',
                    },
                ),
                migrations.CreateModel(
                    name='ExternalTable',
                    fields=[
                        ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        ('external_id', models.CharField(blank=True, db_index=True, default='', max_length=255)),
                        ('synced_at', models.DateTimeField(blank=True, null=True)),
                        ('name', models.CharField(max_length=100, unique=True)),
                        ('label', models.CharField(blank=True, default='', max_length=100)),
                        ('in_sidebar', models.BooleanField(default=True)),
                        ('columns', models.JSONField(blank=True, default=list)),
                        ('rows', models.PositiveIntegerField(default=0)),
                        ('position', models.PositiveIntegerField(default=0)),
                        ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={
                        'db_table': 'crm_externaltable',
                        'ordering': ['position', 'name'],
                    },
                ),
                migrations.AddConstraint(
                    model_name='externalrecord',
                    constraint=models.UniqueConstraint(fields=('table', 'external_id'), name='crm_external_record_unique'),
                ),
                migrations.AddConstraint(
                    model_name='externallink',
                    constraint=models.UniqueConstraint(fields=('record', 'lead'), name='crm_external_link_unique'),
                ),
            ],
            database_operations=[],
        ),
    ]
