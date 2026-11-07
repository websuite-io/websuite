"""
Produkte und Leistungen aus dem NocoDB-Spiegel übernehmen:
`manage.py leistungen_nocodb_import [--probe] [--nur produkte|leistungen] [--mit-angeboten] [--user <name>]`.

Reihenfolge bei der ersten Übernahme: `--nur produkte`, dann `projekte_nocodb_import`, dann ohne
`--nur` (die Leistungen finden dann ihr Projekt), zuletzt `tickets_nocodb_import`. Ein zweiter Lauf
legt nichts doppelt an. Regeln: `importer.py`.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.backend.database.companies import named_company
from core.backend.i18n import tr
from modules.crm.public import TakeoverError, write_takeover_report

from ...importer import run


class Command(BaseCommand):
    help = "Produkte und Leistungen aus dem NocoDB-Spiegel des CRM übernehmen."

    def add_arguments(self, parser):
        parser.add_argument("--probe", action="store_true", help="Nur zeigen, was sich ändert - nichts speichern.")
        parser.add_argument("--nur", choices=("produkte", "leistungen"), default="",
                            help="Nur die Produkte oder nur die Leistungen.")
        parser.add_argument("--mit-angeboten", action="store_true",
                            help="Angebote (Lexware quotation) als geplante Leistungen übernehmen.")
        parser.add_argument("--user", help="Konto, das als „angelegt von“ eingetragen wird.")
        parser.add_argument("--unternehmen", help="Unternehmen (Kurzzeichen, Name oder Kennung) - ohne: das erste.")

    def handle(self, *args, **options):
        user = None
        if options["user"]:
            user = get_user_model().objects.filter(username=options["user"]).first()
            if user is None:
                raise CommandError(tr("Kein Konto {name}.", name=repr(options["user"])))
        company = named_company(options.get("unternehmen"))
        if company is None:
            raise CommandError(tr("Kein Unternehmen {name}.", name=repr(options["unternehmen"])))
        try:
            reports = run(company=str(company.pk), only=options["nur"], probe=options["probe"], user=user,
                          with_quotes=options["mit_angeboten"])
        except TakeoverError as error:
            raise CommandError(str(error)) from error
        for name, report in reports.items():
            write_takeover_report(self.stdout.write, self.style, name, report)
        if options["probe"]:
            self.stdout.write(tr("Probe - nichts gespeichert."))
        else:
            self.stdout.write(self.style.SUCCESS(tr("Übernommen.")))
