"""
Die Zeitplaene der Module ausfuehren (`platform/schedules.py`).

    manage.py run_schedules              einmal: was faellig ist (systemd-Timer je Minute)
    manage.py run_schedules --loop       als Dienst: jede Minute nachsehen (dev.sh, Container) - und die Dienste
                                         der Module betreuen (`platform/services.py`)
    manage.py run_schedules --only NAME  diese eine Aufgabe, faellig oder nicht („Jetzt ausfuehren“)
"""

import signal
import sys
import time

from django.core.management.base import BaseCommand, CommandError

from core.backend.platform import schedules
from core.backend.registry.state import is_enabled


class Command(BaseCommand):
    help = "Führt die fälligen Aufgaben der Module aus."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Weiterlaufen und jede Minute nachsehen.")
        parser.add_argument("--only", help="Nur diese Aufgabe, auch wenn sie nicht fällig ist.")
        parser.add_argument("--by", default="zeitplan", help="Wer gestartet hat - steht beim letzten Lauf.")

    def handle(self, *args, **options):
        if options["only"]:
            schedule = schedules.find(options["only"])
            if schedule is None:
                raise CommandError(f"Keine Aufgabe {options['only']!r}.")
            if not is_enabled(schedule.module):
                raise CommandError(f"{schedule.module} ist abgeschaltet - {schedule.name} läuft nicht.")
            if not schedules.run(schedule, by=options["by"]):
                self.stdout.write(f"{schedule.name} läuft schon.")
            return
        if not options["loop"]:
            for name in schedules.run_due():
                self.stdout.write(f"{name}: {schedules.last_run(name).get('state')}")
            return
        # Als Dienst betreut dieser Prozess auch die Dienste der Module (Core 1.3.8, `platform/services.py`).
        from core.backend.platform.services import Supervisor

        supervisor = Supervisor()
        # systemd und Docker beenden mit SIGTERM - dann die Dienste anhalten lassen (`finally`), nicht abreissen.
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        try:
            while True:
                supervisor.sync()
                for name in schedules.run_due():
                    self.stdout.write(f"{name}: {schedules.last_run(name).get('state')}")
                time.sleep(60)
        finally:
            supervisor.stop_all()
