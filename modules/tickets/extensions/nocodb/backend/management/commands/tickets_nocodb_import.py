"""
Tickets aus dem NocoDB-Spiegel übernehmen: `manage.py tickets_nocodb_import [--probe] [--ohne-projekt] [--user <name>]`.

 nach den Projekten (`projekte_nocodb_import`).
Ein zweiter Lauf legt nichts doppelt an. Regeln: `importer.py`.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.backend.database.companies import named_company
from core.backend.i18n import tr
from modules.crm.public import TakeoverError, write_takeover_report

from ...importer import run


class Command(BaseCommand):
    help = "Tickets aus dem NocoDB-Spiegel des CRM übernehmen."

    def add_arguments(self, parser):
        parser.add_argument("--probe", action="store_true", help="Nur zeigen, was sich ändert - nichts speichern.")
        parser.add_argument("--ohne-projekt", action="store_true",
                            help="Tickets ohne Projekt (und damit ohne Organisation) als T{n} übernehmen.")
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
            reports = run(company=str(company.pk), probe=options["probe"], user=user, without_project=options["ohne_projekt"])
        except TakeoverError as error:
            raise CommandError(str(error)) from error
        for name, report in reports.items():
            write_takeover_report(self.stdout.write, self.style, name, report)
        if options["probe"]:
            self.stdout.write(tr("Probe - nichts gespeichert."))
        else:
            self.stdout.write(self.style.SUCCESS(tr("Übernommen.")))
