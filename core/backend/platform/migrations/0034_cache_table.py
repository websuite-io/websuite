"""Die Tabelle des gemeinsamen Zwischenspeichers (`CACHES` in settings.py, Core 1.3.8)."""

from django.core.management.commands.createcachetable import Command
from django.db import migrations


def create(apps, schema_editor):
    # Direkt, nicht ueber `createcachetable` - das legt nur an, was die Einstellungen gerade nennen.
    command = Command()
    command.verbosity = 0
    command.create_table(schema_editor.connection.alias, "core_cache", False)


def drop(apps, schema_editor):
    schema_editor.execute(f"DROP TABLE IF EXISTS {schema_editor.quote_name('core_cache')}")


class Migration(migrations.Migration):
    dependencies = [("core", "0033_custom_table_counter")]

    operations = [migrations.RunPython(create, drop)]
