"""
`Footer` gehoert seit dem 21.10.2026 der Erweiterung `desktop.support` - hier verlaesst das Modell
nur den Zustand von Django. Die Tabelle `desktop_footer` bleibt; `desktop_support.0001` uebernimmt sie.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("desktop", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="Footer")],
            database_operations=[],
        ),
    ]
