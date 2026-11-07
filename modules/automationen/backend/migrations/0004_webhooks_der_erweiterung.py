"""
Die Abonnements eingespielter Automationen gehören der Erweiterung, die sie gebracht hat
(`automationen.n8n`), nicht dem Modul. Sonst liefen sie weiter, wenn man n8n in den
Einstellungen der Automationen abschaltet (`events.py` prüft `hook.module`).
"""

from django.db import migrations


def der_erweiterung(apps, schema_editor):
    Automation = apps.get_model("automationen", "Automation")
    Webhook = apps.get_model("core", "Webhook")
    for automation in Automation.objects.exclude(webhook_id=""):
        Webhook.objects.filter(pk=automation.webhook_id, module="automationen").update(
            module=f"automationen.{automation.provider}"
        )


def dem_modul(apps, schema_editor):
    Webhook = apps.get_model("core", "Webhook")
    Webhook.objects.filter(module__startswith="automationen.").update(module="automationen")


class Migration(migrations.Migration):
    dependencies = [
        ("automationen", "0003_rules"),
        ("core", "0011_webhooks"),
    ]

    operations = [migrations.RunPython(der_erweiterung, dem_modul)]
