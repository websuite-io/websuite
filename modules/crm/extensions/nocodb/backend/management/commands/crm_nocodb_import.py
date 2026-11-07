"""
Organisationen und Kontakte aus NocoDB uebernehmen: `manage.py crm_nocodb_import [--user <name>] [--unternehmen <Kurzzeichen>] [--dry-run]`.

`--unternehmen` (CRM 0.8): in welches Unternehmen - Kurzzeichen, Name oder Kennung; ohne das erste.

Zugang und Tabelle kommen aus der Umgebung (`nocodb.py`). Die uebrigen Tabellen
der Base (Sales, Projekte, Abos, Tickets …) kommen als Spiegel mit. Ein zweiter Lauf legt
nichts doppelt an und uebernimmt nur, was sich in NocoDB geaendert hat. Am Ende
steht immer ein Bericht - auch nach einem Lauf, der nichts geaendert hat.
"""

import dataclasses

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.backend.i18n import tr

from ... import nocodb, nocodb_config


class Command(BaseCommand):
    help = "Organisationen (mit Status) und Kontakte aus NocoDB übernehmen."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Konto, das als „angelegt von“ eingetragen wird.")
        parser.add_argument("--unternehmen", help="Unternehmen (Kurzzeichen, Name oder Kennung) - ohne: das erste.")
        parser.add_argument("--dry-run", action="store_true", help="Nur zählen, nichts speichern.")
        parser.add_argument("--job", action="store_true", help="Den Stand nach DATA_DIR/crm_sync.json schreiben (Knopf in den Einstellungen).")

    def handle(self, *args, **options):
        if not options["job"]:
            self.run(options)  # kein `return`: Django schriebe einen Rueckgabewert als Text aus
            return
        state = nocodb_config.read_sync()
        try:
            report = self.run(options)
        except Exception as error:  # der Stand muss auch nach einem Absturz stimmen
            nocodb_config.write_sync({**state, "state": "failed", "finished_at": timezone.now().isoformat(), "error": str(error)})
            raise
        nocodb_config.write_sync({
            **state, "state": "done", "finished_at": timezone.now().isoformat(), "report": dataclasses.asdict(report),
        })

    def run(self, options):
        user = None
        if options["user"]:
            user = get_user_model().objects.filter(username=options["user"]).first()
            if user is None:
                raise CommandError(f"Kein Konto {options['user']!r}.")
        company = self.company(options.get("unternehmen"))
        try:
            cfg = nocodb.config()
            rows = nocodb.fetch(cfg)
            self.stdout.write(f"{len(rows)} Zeilen aus NocoDB geholt.")
            with transaction.atomic():
                mapping = nocodb.effective_mapping(nocodb_config.read()["mapping"])
                report = nocodb.import_rows(rows, user=user, skip=nocodb.link_fields(cfg), mapping=mapping,
                                            company=company)
                nocodb.import_linked(cfg, report, user=user)
                if options["dry_run"]:
                    transaction.set_rollback(True)
                    self.stdout.write("Probelauf - nichts gespeichert.")
        except nocodb.NocoDBError as error:
            raise CommandError(str(error)) from error

        created = report.created
        self.stdout.write(
            f"Neu: {created['organizations']} Organisationen, {created['contacts']} Kontakte"
            f" · aktualisiert: {report.updated} · unverändert: {report.unchanged}"
        )
        for table, (count, linked) in sorted(report.linked.items()):
            self.stdout.write(f"{table}: {count} Zeilen, {linked} mit einer Organisation verknüpft")
        for status, count in report.status_unmapped.items():
            self.stdout.write(self.style.WARNING(f"Status {status!r} ohne Zuordnung ({count}×) - als „Lead“ übernommen."))
        if report.phones_skipped:
            self.stdout.write(f"{report.phones_skipped} Telefonnummern nicht zu deuten - leer gelassen.")
        for taken in report.numbers_taken:
            self.stdout.write(self.style.WARNING(tr("{name}: {wanted} ist schon vergeben - bekommt {got}.", **taken)))
        for line in report.conflicts:
            self.stdout.write(self.style.WARNING(f"Konflikt: {line}"))
        for line in report.errors:
            self.stdout.write(self.style.ERROR(line))
        return report

    @staticmethod
    def company(wanted):
        """Das Unternehmen zu `--unternehmen` - `None` (das erste), wenn nichts genannt ist."""
        if not wanted:
            return None
        from django.db.models import Q

        from core.backend.platform.models import Company

        condition = Q(short__iexact=wanted) | Q(name__iexact=wanted)
        try:
            import uuid

            condition |= Q(pk=uuid.UUID(str(wanted)))
        except ValueError:
            pass
        found = Company.objects.filter(condition).first()
        if found is None:
            raise CommandError(f"Kein Unternehmen {wanted!r}.")
        return str(found.pk)
