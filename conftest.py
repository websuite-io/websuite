"""
Fuer jeden Test ein eigener Datenordner.

`DATA_DIR/modules.json` sagt, welche Module abgeschaltet sind, und wird zur
Laufzeit gelesen. Ohne das hier schriebe ein Test, der ein Modul abschaltet, in
die echte Datei unter `core/data/` - und ein Entwickler, der lokal das CRM
abgeschaltet hat, saehe die CRM-Tests scheitern.
"""

from pathlib import Path

import pytest

# Fremdcode im Modul (`modules/<name>/server/`) laeuft nicht in modulstack.app,
# sondern als eigener Dienst gegen fremde Bibliotheken - etwa die Erweiterung
# fuer Libre Workspace. Seine Tests laufen dort, nicht hier.
collect_ignore_glob = ["modules/*/server/*"]


def pytest_addoption(parser):
    parser.addoption("--mailserver", action="store_true", default=False,
                     help="Auch die Tests gegen einen echten Mailserver (GreenMail im Container, braucht Docker).")


#: Gibt es WebSuite? In der veroeffentlichten Kopie des Core (`websuite-io/modulstack`) nicht - dort fehlen auch ihre Module.
WEBSUITE = (Path(__file__).parent / "products" / "websuite" / "product.json").exists()


def pytest_collection_modifyitems(config, items):
    """
    Tests mit `@pytest.mark.mailserver` starten einen Container - nur mit `--mailserver`. Tests mit
    `@pytest.mark.websuite` brauchen WebSuite und ihre Module - ohne sie (Kopie des Core) uebersprungen.
    """
    mail = None if config.getoption("--mailserver") else pytest.mark.skip(reason="braucht --mailserver (npm run test:mail)")
    websuite = None if WEBSUITE else pytest.mark.skip(reason="braucht WebSuite und ihre Module")
    for item in items:
        if mail and "mailserver" in item.keywords:
            item.add_marker(mail)
        if websuite and "websuite" in item.keywords:
            item.add_marker(websuite)


@pytest.fixture(autouse=True)
def _eigener_datenordner(settings, tmp_path_factory):
    settings.DATA_DIR = tmp_path_factory.mktemp("data")


@pytest.fixture(autouse=True)
def _eigene_tabellen_vergessen():
    """
    Eigene Tabellen (Core 1.3.4) stehen zur Laufzeit in der Registry - nach jedem Test vergessen, denn
    die Zeilen dahinter rollt die Datenbank zurueck. Die naechste Anfrage liest neu ein.
    """
    yield
    from core.backend.database.custom_tables import forget

    forget()
