"""
Reads a backup file into the database, from the command line.

This is the bridge off the machine. It is also how the existing scripts got
here, so it has to be faithful rather than clever: ids are kept, references are
kept, and running it twice changes nothing.

Everything it actually does now lives in `core/backend/platform/backup.py` - the same code the
`/api/account/import` endpoint runs. This file is the command-line wrapper
around it: find the user, read the file, print what happened.
"""

import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.backend.platform.backup import check_header, files_from_data_urls, restore_atomically


class Command(BaseCommand):
    help = "Importiert eine modulstack-backup-JSON-Datei in die Datenbank."

    def add_arguments(self, parser):
        parser.add_argument("path", help="Pfad zur modulstack-JJJJ-MM-TT.json")
        parser.add_argument(
            "--user",
            required=True,
            help="Benutzername, dem die Daten gehören sollen.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Nur zählen, nichts schreiben.",
        )
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Die Zeilen dieses Benutzers vorher löschen, statt zu verschmelzen.",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        try:
            user = User.objects.get(username=options["user"])
        except User.DoesNotExist:
            raise CommandError(f"Kein Benutzer namens {options['user']!r}.")

        try:
            with open(options["path"], encoding="utf-8") as handle:
                backup = json.load(handle)
        except OSError as error:
            raise CommandError(f"Datei nicht lesbar: {error}")
        except json.JSONDecodeError as error:
            raise CommandError(f"Keine gültige JSON-Datei: {error}")

        try:
            check_header(backup)
        except ValueError as error:
            raise CommandError(str(error))

        data = backup.get("data") or {}
        files = backup.get("files") or []

        self.stdout.write(f"Sicherung vom {backup.get('exportedAt', 'unbekannt')}")
        for store, rows in sorted(data.items()):
            self.stdout.write(f"  {len(rows):>5}  {store}")
        self.stdout.write(f"  {len(files):>5}  files")

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("Probelauf - nichts geschrieben."))
            return

        written = restore_atomically(
            user,
            data,
            files_from_data_urls(files),
            replace=options["replace"],
        )

        self.stdout.write(self.style.SUCCESS("Importiert:"))
        for name, count in written.items():
            self.stdout.write(f"  {count:>5}  {name}")
