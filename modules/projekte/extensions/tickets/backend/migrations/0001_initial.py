"""
`TicketLink` zieht aus dem Modul `projekte` in diese Erweiterung - nur im Zustand von Django.
Die Tabelle `projekte_ticketlink` legte `projekte.0003` an; sie bleibt mit allen Zeilen stehen.
"""

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("projekte", "0004_ticketlink_zur_erweiterung"),
        ("tickets", "0004_alter_ticketevent_kind"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="TicketLink",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                                      related_name="ticket_links", to="projekte.project")),
                        ("ticket", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                                        related_name="+", to="tickets.ticket")),
                        ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                                   related_name="+", to=settings.AUTH_USER_MODEL)),
                    ],
                    options={"db_table": "projekte_ticketlink", "ordering": ("-created_at",)},
                ),
            ],
            database_operations=[],
        ),
    ]
