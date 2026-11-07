"""Die mitgelieferten Vorlagen - je Art eine, fuer alle Unternehmen, jede die Voreinstellung ihrer Art."""

from django.db import migrations

# Fest hier und nicht aus `vorlagen.EXAMPLES`: eine Migration bleibt, wie sie war.
EXAMPLES = [
    ("opening", "Opening – Erstgespräch", "## Opening mit {organisation} am {datum}\nGesprächspartner: {ansprechpartner}\n\n"
     "## Ziel des Gesprächs\n- \n\n## Situation heute\n- Wie arbeiten Sie heute?\n- Was läuft gut, was nicht?\n\n"
     "## Bedarf und Schmerzpunkte\n- \n\n## Nächster Schritt\n- [ ] Setting vereinbaren\n"),
    ("setting", "Setting – Bedarf klären", "## Setting mit {organisation} am {datum}\nTeilnehmer: {teilnehmer}\n\n"
     "## Entscheider und Ablauf\n- Wer entscheidet?\n- Bis wann?\n\n## Anforderungen\n- \n\n## Budget\n- \n\n"
     "## Einwände\n- \n\n## Nächster Schritt\n- [ ] Angebot / Closing-Termin\n"),
    ("closing", "Closing – Abschluss", "## Closing mit {organisation} am {datum}\nGesprächspartner: {ansprechpartner}\n\n"
     "## Angebot\n- Umfang:\n- Preis:\n\n## Offene Fragen und Einwände\n- \n\n## Ergebnis\n- [ ] Zusage\n"
     "- [ ] Bedenkzeit bis:\n- [ ] Absage, Grund:\n\n## Nächste Schritte\n- [ ] Vertrag senden\n- [ ] Onboarding planen\n"),
    ("kundenmeeting", "Kundenmeeting", "## Kundenmeeting mit {organisation} am {datum}\nTeilnehmer: {teilnehmer}\n\n"
     "## Agenda\n1. \n2. \n\n## Stand und Zufriedenheit\n- \n\n## Neue Wünsche\n- \n\n## Vereinbart\n- [ ] \n"),
]


def forwards(apps, schema_editor):
    Template = apps.get_model("crm_gespraeche", "ConversationTemplate")
    if Template.objects.exists():
        return
    for kind, name, body in EXAMPLES:
        Template.objects.create(kind=kind, name=name, body=body, position=0, is_default=True, for_all=True)


class Migration(migrations.Migration):
    dependencies = [("crm_gespraeche", "0001_initial")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
