"""
Die Buchhaltung zieht auf die Verbindung `frappe` um (26.10.2026).

Verbindungen der alten Art `erpnext` werden zu `frappe` - gleiche Zeile, gleiche Kennung, gleiche
Felder (Adresse, API-Schluessel, Geheimnis); die Einstellung der Buchhaltung zeigt also weiter auf
sie, und nichts geht verloren. Rueckwaerts werden nur die Verbindungen zurueckgestellt, die die
Buchhaltung nutzt.
"""

from django.db import migrations


def forwards(apps, schema_editor):
    Connection = apps.get_model("core", "Connection")
    for connection in Connection.objects.filter(kind="erpnext"):
        options = dict(connection.options or {})
        options.setdefault("public_url", "")
        connection.kind = "frappe"
        connection.options = options
        connection.save(update_fields=["kind", "options"])


def backwards(apps, schema_editor):
    Connection = apps.get_model("core", "Connection")
    ErpSettings = apps.get_model("erpnext", "ErpSettings")
    used = [s.connection_id for s in ErpSettings.objects.exclude(connection_id="")]
    Connection.objects.filter(kind="frappe", pk__in=used).update(kind="erpnext")


class Migration(migrations.Migration):

    dependencies = [
        ("erpnext", "0001_initial"),
        ("core", "0006_connection"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
