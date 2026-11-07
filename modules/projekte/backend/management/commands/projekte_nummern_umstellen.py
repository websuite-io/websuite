"""
Die Projekte einmal auf das ID-Schema umstellen: `manage.py projekte_nummern_umstellen [--probe] [--erneut]`.

`PR{n}` zaehlt danach ueber alle Projekte (in der Reihenfolge ihres Anlegens), mit dem Produkt
davor, wenn es eines gibt (`O13418P1PR4`). Tickets an Projekten ziehen ueber `project_renumbered`
mit; Tickets ohne Projekt kommen in das Projekt „Support“ ihrer Organisation (`projekte.tickets`).
Die Regeln stehen in `modules/projekte/backend/numbers.py`.

`--probe` rechnet alles durch und nimmt es zurueck. Ein zweites Umstellen bricht ab, ausser mit
`--erneut`. Entschieden am 25.10.2026 (`docs/module/crm/roadmap/v0-7/nummern.md`, Stufen 2 und 3).
"""

from django.core.management.base import BaseCommand, CommandError

from core.backend.i18n import tr

from ...numbers import RenumberError, renumber, renumbered_at

EXAMPLES = 10


class Command(BaseCommand):
    help = "Projekte einmal auf PR{n} über alle Projekte umstellen (mit Produkt davor)."

    def add_arguments(self, parser):
        parser.add_argument("--probe", action="store_true", help="Nur zeigen, was sich ändert - nichts speichern.")
        parser.add_argument("--erneut", action="store_true", help="Auch umstellen, wenn es schon einmal geschah.")

    def handle(self, *args, **options):
        done = renumbered_at()
        if done and options["probe"]:
            self.stdout.write(self.style.WARNING(
                tr("Die Projektnummern wurden am {at} schon umgestellt.", at=done.get("at", "?"))))
        try:
            result = renumber(probe=options["probe"], again=options["erneut"])
        except RenumberError as error:
            raise CommandError(f"{error} {tr('Noch einmal nur mit --erneut.')}") from error

        plan = result["plan"]
        out = self.stdout.write
        out(tr("{total} Projekte · neue Nummer: {changed} · unverändert: {unchanged}",
               total=plan.total, changed=len(plan.changes), unchanged=plan.unchanged))
        for _, name, old, new in plan.changes[:EXAMPLES]:
            out(f"  {old or '-'} → {new}  {name}")
        if len(plan.changes) > EXAMPLES:
            out("  " + tr("… und {count} weitere", count=len(plan.changes) - EXAMPLES))
        if plan.products:
            out(tr("Produkt aus den Leistungen: {count} Projekte", count=len(plan.products)))
        for label, count in sorted(result["others"].items()):
            out(f"  {label}: {count}")
        if options["probe"]:
            out(tr("Probe - nichts gespeichert."))
        else:
            out(self.style.SUCCESS(tr("Umgestellt.")))
