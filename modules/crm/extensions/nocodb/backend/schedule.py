"""
Der Abgleich mit NocoDB nach Zeitplan - als Aufgabe des Core (`register_schedule` in `apps.py`).

Wie oft, stellt der Administrator in den Einstellungen des CRM ein (`interval_minutes`,
0 = nur von Hand). Gestartet wird vom Dienst `run_schedules`, auch wenn niemand das
CRM offen hat. Der Stand steht wie beim Knopf „Jetzt abgleichen“ in `crm_sync.json`,
die Seite der Einstellungen zeigt also beides gleich.
"""

import io
import os

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from . import nocodb, nocodb_config


def interval_minutes() -> int:
    return int(nocodb_config.read().get("interval_minutes") or 0)


def sync() -> str:
    from .api import sync_state

    if sync_state().get("state") == "running":
        return "Ein Abgleich läuft schon."
    nocodb.config()  # ohne Verbindung scheitert die Aufgabe - mit dem Grund in den Einstellungen
    user = get_user_model().objects.filter(is_staff=True, is_active=True).order_by("pk").first()
    nocodb_config.write_sync({"state": "running", "started_at": timezone.now().isoformat(), "by": "zeitplan",
                              "pid": os.getpid()})
    out = io.StringIO()
    call_command("crm_nocodb_import", user=user.get_username() if user else None, job=True, stdout=out)
    lines = [line for line in out.getvalue().splitlines() if line.startswith("Neu:")]
    return lines[-1] if lines else ""
