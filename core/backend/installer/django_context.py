"""
Der `Context` des Installers aus den laufenden Einstellungen - die Stelle, an
der `runner.py` (ohne Django) auf den echten Server trifft.

Drei Stellschrauben fuer den Betrieb:

- `MODULSTACK_BUILD_CMD` - womit das Frontend gebaut wird; Vorgabe
  `npm run build`. Leer: nicht bauen (ein Server ohne Node).
- `MODULSTACK_RESTART_FILE` - wie der Server auf einem Linux-Server neu startet: die App
  schreibt diese Datei, die root-Einheit `modulstack-restart.path` sieht das und startet die
  Dienste neu (`update.sh --setup-units`). Ohne `sudo` - so laufen die Dienste mit
  `NoNewPrivileges` (Sicherheits-Review vom 22.10.2026).
- `MODULSTACK_RESTART_CMD` - sonst ein Befehl, etwa ein Neustart des Dienstes oder ein Signal
  an gunicorn. Ohne beides wird `settings.py` angefasst: `runserver` sieht das und laedt neu.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

from django.conf import settings

from core.backend.installer.runner import Context, package_json_dependencies, run_command
from core.backend.registry.activation import core_version


def request_restart() -> None:
    request_file = os.environ.get("MODULSTACK_RESTART_FILE", "").strip()
    if request_file:
        # Schreiben, nicht nur anfassen: die Einheit wartet auf „geschlossen nach dem Schreiben“
        # (`PathChanged`), ein `touch` auf eine vorhandene Datei aendert nur die Zeit.
        from datetime import datetime, timezone

        Path(request_file).write_text(datetime.now(timezone.utc).isoformat() + "\n")
        return
    command = os.environ.get("MODULSTACK_RESTART_CMD", "").strip()
    if command:
        # Losgeloest: der Befehl beendet womoeglich genau diesen Prozess.
        subprocess.Popen(shlex.split(command), start_new_session=True)
        return
    import core.backend.config.settings as settings_module

    Path(settings_module.__file__).touch()


def forget_settings(name: str) -> None:
    from core.backend.platform.models import ModuleSettings

    ModuleSettings.objects.filter(module=name).delete()


def build_command() -> list[str] | None:
    raw = os.environ.get("MODULSTACK_BUILD_CMD")
    if raw is None:
        return ["npm", "run", "build"]
    return shlex.split(raw) or None


def context() -> Context:
    root = Path(settings.REPO_ROOT)
    # Jeder Befehl sieht denselben Datenordner und dasselbe Produkt wie dieser
    # Server - sonst migrierte der Probestart eine andere Datenbank.
    child_env = {
        "MODULSTACK_DATA_DIR": str(settings.DATA_DIR),
        "MODULSTACK_PRODUCT": settings.PRODUCT.name,
    }

    def run(cmd, env):
        return run_command(cmd, {**child_env, **env})

    return Context(
        data_dir=Path(settings.DATA_DIR),
        root=root,
        core_version=core_version(),
        installed={m.name: m.depends_on for m in settings.PRODUCT.modules},
        manage=[sys.executable, str(root / "core" / "backend" / "manage.py")],
        build=build_command(),
        restart=request_restart,
        run=run,
        forget_settings=forget_settings,
        npm_packages=package_json_dependencies(root),
        versions=running_versions(),
        builtin=settings.PRODUCT.shipped,
    )


def running_versions() -> dict[str, str]:
    """Was dieser Prozess geladen hat, mit Version - Module und Erweiterungen."""
    return {
        **{m.name: m.version for m in settings.PRODUCT.modules},
        **{e.id: e.version for e in settings.PRODUCT.extensions},
    }
