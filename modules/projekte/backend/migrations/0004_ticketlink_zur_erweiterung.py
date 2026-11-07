"""
`TicketLink` gehoert seit dem 21.10.2026 der Erweiterung `projekte.tickets` - hier verlaesst das
Modell nur den Zustand von Django. Die Tabelle `projekte_ticketlink` bleibt mit allen Zeilen;
`projekte_tickets.0001` uebernimmt sie.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("projekte", "0003_ticketlink"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="TicketLink")],
            database_operations=[],
        ),
    ]
