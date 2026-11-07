#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path

# Die Pakete `core` und `modules` liegen an der Repo-Wurzel, zwei Ebenen hoeher.
# Python setzt beim Start den Ordner dieses Skripts an den Anfang des Suchpfads -
# dann verdeckte `core/backend/platform/` das Modul `platform` der
# Standardbibliothek. Deshalb ersetzt die Wurzel diesen Eintrag, statt sich
# davorzustellen.
_HIER = Path(__file__).resolve().parent
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != _HIER]
sys.path.insert(0, str(_HIER.parents[1]))


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.backend.config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
