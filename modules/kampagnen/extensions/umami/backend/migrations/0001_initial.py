"""
`LeadJourney` zieht aus dem Modul `kampagnen` in diese Erweiterung - nur im Zustand von Django.
Die Tabelle `kampagnen_leadjourney` legte `kampagnen.0002` an; sie bleibt stehen.
"""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("kampagnen", "0004_leadjourney_zur_erweiterung"),
        ("crm", "0006_call_types"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="LeadJourney",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("visitor_ids", models.JSONField(blank=True, default=list)),
                        ("events", models.JSONField(blank=True, default=list)),
                        ("errors", models.JSONField(blank=True, default=list)),
                        ("fetched_at", models.DateTimeField()),
                        ("lead", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="+",
                                                      to="crm.lead")),
                        ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                                   related_name="+", to=settings.AUTH_USER_MODEL)),
                    ],
                    options={"db_table": "kampagnen_leadjourney"},
                ),
            ],
            database_operations=[],
        ),
    ]
