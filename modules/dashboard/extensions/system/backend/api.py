"""
Werte des Servers fuer die Ueberwachungs-Widgets - nur fuer Administratoren.

Nur aus der Standardbibliothek, ohne `psutil`: Last, Kerne, Speicherplatz des
Datenordners, Arbeitsspeicher (wo das Betriebssystem ihn verraet), Laufzeit des
Prozesses, Python und Datenbank. Was sich auf diesem System nicht lesen laesst,
kommt als `null` - die Oberflaeche schreibt dann „nicht verfuegbar“ statt einer
erfundenen Zahl.
"""

import os
import platform
import shutil
import time

from django.conf import settings
from django.db import connection
from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.registry.activation import core_version
from core.backend.registry.state import disabled_modules
from core.backend.i18n import tr

router = Router(auth=django_auth)

#: Wann dieser Prozess gestartet ist - die Laufzeit des Servers.
STARTED = time.time()


def require_staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Serverwerte sieht nur ein Administrator."))


def memory() -> dict | None:
    """Gesamt und verfuegbar in Bytes - unter Linux aus `/proc/meminfo`, sonst nur gesamt."""
    try:
        with open("/proc/meminfo", encoding="ascii") as handle:
            values = {
                line.split(":")[0]: int(line.split()[1]) * 1024 for line in handle if ":" in line
            }
        return {"total": values["MemTotal"], "available": values.get("MemAvailable")}
    except (OSError, KeyError, ValueError):
        pass
    try:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        return {"total": total, "available": None}
    except (ValueError, OSError, AttributeError):
        return None


def database_ok() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001 - jeder Fehler heisst: nicht erreichbar
        return False


@router.get("")
def system(request):
    require_staff(request)
    try:
        load = os.getloadavg()
    except (OSError, AttributeError):
        load = None
    disk = shutil.disk_usage(settings.DATA_DIR)
    disabled = disabled_modules(settings.DATA_DIR)
    return {
        "host": platform.node(),
        "os": f"{platform.system()} {platform.release()}",
        "cpu": {"cores": os.cpu_count(), "load": list(load) if load else None},
        "memory": memory(),
        "disk": {"total": disk.total, "used": disk.used, "free": disk.free},
        "uptime": time.time() - STARTED,
        "python": platform.python_version(),
        "core": core_version(),
        "services": [
            {"name": "api", "label": "API", "ok": True},
            # `label_en` daneben - das Widget waehlt nach Sprache (`inLanguage`).
            {"name": "database", "label": "Datenbank", "label_en": "Database", "ok": database_ok()},
            *(
                {"name": spec.name, "label": spec.label or spec.name, "label_en": spec.label_en,
                 "ok": spec.name not in disabled, "module": True}
                for spec in settings.PRODUCT.modules
            ),
        ],
    }
