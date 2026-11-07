"""
Einen Auftrag des Installers ausfuehren - im eigenen Prozess.

Gestartet von `POST /api/modules/install` bzw. `…/uninstall`, losgeloest vom
Server: der Auftrag laeuft weiter, waehrend der Server Anfragen beantwortet,
und er ueberlebt den Neustart, den er am Ende selbst anfordert.

    manage.py run_module_job <id>
"""

import os

from django.core.management.base import BaseCommand
from django.conf import settings
from django.utils import translation

from core.backend.installer import jobs, runner
from core.backend.installer.django_context import context


class Command(BaseCommand):
    help = "Fuehrt einen Installations- oder Deinstallationsauftrag aus."

    def add_arguments(self, parser):
        parser.add_argument("job_id")

    def handle(self, job_id, **options):
        # Gesetzt von `modules_api.start_job`: die Sprache dessen, der den Auftrag gestartet hat.
        translation.activate(os.environ.get("MODULSTACK_LANGUAGE") or settings.LANGUAGE_CODE)
        job = jobs.load(settings.DATA_DIR, job_id)
        ctx = context()
        if job.kind == "install" and job.options.get("builtin"):
            # Ein eingebautes Modul wieder aufnehmen - der Code liegt im Baum, kein Paket (Core 1.3.9).
            runner.install_builtin(ctx, job)
        elif job.kind in ("install", "update"):
            package = jobs.jobs_dir(settings.DATA_DIR) / f"{job.id}.zip"
            (runner.install if job.kind == "install" else runner.update)(ctx, job, package)
        else:
            runner.uninstall(ctx, job)
        self.stdout.write(f"{job.id}: {job.status}")
