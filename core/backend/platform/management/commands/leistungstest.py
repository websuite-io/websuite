"""
`manage.py leistungstest [--scale N] [--nur-messen] [--grenzen datei.json] [--json]` - grosse
Demo-Bestaende anlegen und die wichtigsten Listen und Endpunkte messen (Core 1.3.8,
`platform/load_test.py`). Nur in einer Wegwerf-Datenbank: `MODULSTACK_DEMO=1` und ein eigenes
`MODULSTACK_DATA_DIR` - `core/tools/leistung.sh` (`npm run leistung`) richtet beides ein.

Endet mit Fehlercode 1, wenn ein Messpunkt seine Grenze reisst.
"""

import json
import sys

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Grosse Demo-Daten anlegen und Listen messen (nur Wegwerf-Datenbank)."

    def add_arguments(self, parser):
        parser.add_argument("--scale", type=int, default=1, help="Faktor fuer die Demo-Anbieter (1000: 50 000 Organisationen).")
        parser.add_argument("--nur-messen", action="store_true", help="Nichts anlegen, nur messen.")
        parser.add_argument("--wiederholen", type=int, default=3, help="Messungen je Punkt (Median).")
        parser.add_argument("--grenzen", default="", help="JSON-Datei {name: {max_ms, max_queries}}.")
        parser.add_argument("--nur", default="", help="Nur Messpunkte, deren Name so beginnt.")
        parser.add_argument("--json", action="store_true")

    def handle(self, *args, **options):
        from core.backend.platform import load_test

        try:
            load_test.require_throwaway()
        except load_test.LoadTestRefused as error:
            raise CommandError(str(error)) from error
        limits = {}
        if options["grenzen"]:
            with open(options["grenzen"], encoding="utf-8") as handle:
                limits = json.load(handle)
        if options["nur_messen"]:
            ctx, generated, seconds = load_test.context(options["scale"]), [], 0.0
        else:
            ctx, generated, seconds = load_test.generate(options["scale"])
        rows = load_test.measure(ctx, repeat=max(1, options["wiederholen"]), limits=limits, only=options["nur"])
        sizes = load_test.counts()
        if options["json"]:
            self.stdout.write(json.dumps({"scale": options["scale"], "seconds": round(seconds, 1),
                                          "generated": generated, "rows": sizes,
                                          "checks": [r.as_dict() for r in rows]}, ensure_ascii=False, indent=2))
        else:
            if generated:
                self.stdout.write(f"Erzeugt mit Faktor {options['scale']} in {seconds:.0f} s:")
                for line in generated:
                    self.stdout.write(f"  {'✓' if line['ok'] else '✗'} {line['module']}: {line['result']}")
            self.stdout.write("Bestand: " + ", ".join(f"{name} {count}" for name, count in sizes.items() if count))
            self.stdout.write("")
            self.stdout.write(load_test.table(rows))
        if any(not r.ok and not r.skipped for r in rows):
            sys.exit(1)
