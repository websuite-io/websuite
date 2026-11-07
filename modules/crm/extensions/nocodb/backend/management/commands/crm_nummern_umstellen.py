"""
Die Organisationen einmal auf `O{KontaktID}` umstellen: `manage.py crm_nummern_umstellen [--probe] [--erneut]`.

Je Organisation gilt die kleinste KontaktID ihrer NocoDB-Zeilen (`external_data.rows`); wer keine
hat, zaehlt hinter der hoechsten weiter. Kontakte, Chronik und - ueber das Signal
`organization_renumbered` - Tickets und Projekte ziehen mit. Die Regeln stehen im CRM
(`modules/crm/backend/numbers.py`); die Erweiterung liefert nur die Nummern, weil nur sie die
KontaktID kennt.

`--probe` rechnet alles durch und nimmt es zurueck. Ein zweites Umstellen bricht ab, ausser mit
`--erneut`. Entschieden am 25.10.2026 (`docs/module/crm/roadmap/v0-7/nummern.md`).
"""

from django.core.management.base import BaseCommand, CommandError

from core.backend.i18n import tr
from modules.crm.public import RenumberError, organizations_renumbered_at, renumber_organizations

from ... import nocodb

EXAMPLES = 10


class Command(BaseCommand):
    help = "Organisationen einmal auf O{KontaktID} aus NocoDB umstellen."

    def add_arguments(self, parser):
        parser.add_argument("--probe", action="store_true", help="Nur zeigen, was sich ändert - nichts speichern.")
        parser.add_argument("--erneut", action="store_true", help="Auch umstellen, wenn es schon einmal geschah.")

    def handle(self, *args, **options):
        wanted = nocodb.contact_numbers()
        if not wanted:
            raise CommandError(tr("Keine Organisation hat eine KontaktID - erst aus NocoDB übernehmen."))
        done = organizations_renumbered_at()
        if done and options["probe"]:
            self.stdout.write(self.style.WARNING(tr("Die Nummern wurden am {at} schon umgestellt.", at=done.get("at", "?"))))
        try:
            result = renumber_organizations(wanted, probe=options["probe"], again=options["erneut"])
        except RenumberError as error:
            raise CommandError(f"{error} {tr('Noch einmal nur mit --erneut.')}") from error

        plan = result["plan"]
        out = self.stdout.write
        out(tr("{total} Organisationen: {with_number} mit KontaktID, {without} ohne (zählen dahinter weiter).",
               total=plan.total, with_number=plan.total - plan.without, without=plan.without))
        out(tr("Neue Nummer: {changed} · unverändert: {unchanged}", changed=len(plan.changes), unchanged=plan.unchanged))
        for _, name, old, new in plan.changes[:EXAMPLES]:
            out(f"  O{old} → O{new}  {name}")
        if len(plan.changes) > EXAMPLES:
            out("  " + tr("… und {count} weitere", count=len(plan.changes) - EXAMPLES))
        for _, name, wanted_number, got, holder in plan.collisions:
            out(self.style.WARNING(tr("{name}: O{wanted} hat schon {holder} - bekommt O{got}.",
                                      name=name, wanted=wanted_number, holder=holder, got=got)))
        out(tr("Mitgezogen: {contacts} Kontakte, {activities} Chronik-Einträge", contacts=result["contacts"],
               activities=result["activities"]))
        for label, count in sorted(result["others"].items()):
            out(f"  {label}: {count}")
        if options["probe"]:
            out(tr("Probe - nichts gespeichert."))
        else:
            out(self.style.SUCCESS(tr("Umgestellt.")))
