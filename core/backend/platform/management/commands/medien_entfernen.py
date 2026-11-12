"""
`manage.py medien_entfernen <modul>` - alle Medien eines Moduls (`core_media`) samt Dateien loeschen (Core 1.3.11).

Der Installer ruft es beim Deinstallieren mit „Tabellen loeschen“ (`installer/runner.py`): gehen die Inhalte, gehen
ihre Dateien mit. Ohne Loeschen der Tabellen bleiben auch die Medien.
"""

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Alle Medien eines Moduls löschen."

    def add_arguments(self, parser):
        parser.add_argument("module")

    def handle(self, *args, **options):
        from core.backend.platform.media import drop_module

        self.stdout.write(f"{drop_module(options['module'])} Medien gelöscht.")
