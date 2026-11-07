"""
Prueft gegen eine echte Nextcloud den ganzen Weg Portal → Deck → Inbox (`backend/probe.py`):

    manage.py nextcloud_probe --connection <id oder Name> --board <id oder Name>
                              [--ordner "/Kunden/Test GmbH"] [--behalten] [--lang en]

Legt eine Probekarte und Testdateien an und raeumt sie danach wieder weg (ausser `--behalten`).
Schreibt nichts in die Datenbank (keine Warteschlange, keine Tickets). Endet mit Fehlercode 1,
wenn die Nextcloud nicht bereit ist.
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import translation

from core.backend.i18n import tr
from core.backend.platform import connections
from core.backend.platform.models import Connection

from ...probe import Probe


def find_connection(value: str):
    found = connections.get(value, "nextcloud")
    if found is not None:
        return found
    matches = list(Connection.objects.filter(kind="nextcloud", label__iexact=value.strip())[:2])
    if len(matches) > 1:
        raise CommandError(tr("Mehrere Verbindungen heißen „{name}“ – bitte die Kennung angeben.", name=value))
    if not matches:
        raise CommandError(tr("Keine Nextcloud-Verbindung „{name}“.", name=value))
    return matches[0]


class Command(BaseCommand):
    help = "Prüft eine Nextcloud-Verbindung gegen den echten Server: Deck, WebDAV, Anhänge, Kalender."

    def add_arguments(self, parser):
        parser.add_argument("--connection", required=True, help="Kennung oder Name der Verbindung (Art nextcloud)")
        parser.add_argument("--board", required=True, help="Kennung oder Name des Deck-Boards")
        parser.add_argument("--ordner", default="", help="Kundenordner in Nextcloud, etwa \"/Kunden/Test GmbH\"")
        parser.add_argument("--behalten", action="store_true", help="Probekarte und Testdateien nicht löschen")
        parser.add_argument("--lang", default="de", choices=("de", "en"), help="Sprache der Ausgabe")

    def handle(self, *args, **options):
        with translation.override(options["lang"]):
            self.probe(options)

    def probe(self, options):
        connection = find_connection(options["connection"])
        self.stdout.write(tr("Prüfe {label} ({url}) – Board {board}", label=connection.label, url=connection.url,
                             board=options["board"]))
        probe = Probe(connection, options["board"], folder=options["ordner"], keep=options["behalten"],
                      out=self.stdout.write)
        result = probe.run()
        ready = result.ready
        counts = {state: sum(1 for s in result.steps if s.state == state) for state in ("ok", "warn", "fail")}
        self.stdout.write("")
        self.stdout.write(tr("{ok} ✓ · {warn} ! · {fail} ✗", **counts))
        verdict = tr("Bereit für den Echtbetrieb: ja") if ready else tr("Bereit für den Echtbetrieb: nein")
        self.stdout.write(self.style.SUCCESS(verdict) if ready else self.style.ERROR(verdict))
        failed = [s for s in result.steps if s.state == "fail"]
        fixes = result.fixes + [tr("{key} {title}: {detail}", key=s.key, title=s.title, detail=s.detail) for s in failed]
        if fixes:
            self.stdout.write(tr("Im Code oder in Nextcloud anzupassen:"))
            for item in fixes:
                self.stdout.write(f"  - {probe.scrub(item)}")
        if not ready:
            raise CommandError(tr("Nextcloud ist nicht bereit für den Echtbetrieb."), returncode=1)
