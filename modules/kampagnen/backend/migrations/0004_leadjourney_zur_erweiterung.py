"""
`LeadJourney` (der Zwischenspeicher fuer den Weg des Leads) gehoert seit dem 21.10.2026 der
Erweiterung `kampagnen.umami` - hier verlaesst das Modell nur den Zustand von Django. Die Tabelle
`kampagnen_leadjourney` bleibt; `kampagnen_umami.0001` uebernimmt sie.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("kampagnen", "0003_first_touch_on_leads"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="LeadJourney")],
            database_operations=[],
        ),
    ]
