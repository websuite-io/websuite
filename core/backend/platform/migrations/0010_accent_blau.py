"""
Blau ist die Standard-Akzentfarbe (20.10.2026, vorher Orange).

Jedes Konto hatte „orange“ gespeichert, weil das die Vorgabe beim Anlegen war - eine bewusste
Wahl laesst sich davon nicht unterscheiden. Darum gehen alle auf Blau; wer Orange will, waehlt es
unter Einstellungen → Darstellung. Zurueck geht nur die Vorgabe, nicht die Konten.
"""

from django.db import migrations, models


def to_blue(apps, schema_editor):
    apps.get_model("core", "UserSettings").objects.filter(accent="orange").update(accent="blau")


class Migration(migrations.Migration):
    dependencies = [("core", "0009_linked_app")]

    operations = [
        migrations.AlterField(
            model_name="usersettings",
            name="accent",
            field=models.CharField(default="blau", max_length=20),
        ),
        migrations.RunPython(to_blue, migrations.RunPython.noop),
    ]
