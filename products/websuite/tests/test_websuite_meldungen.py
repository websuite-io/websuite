"""
Jede Meldung der Module von WebSuite hat Englisch - im Katalog ihres eigenen Moduls
(`messages.py` neben der `apps.py`), wie die des Core (`core/backend/i18n/test_i18n.py`).
"""

from pathlib import Path

from core.backend.i18n.scan import problems

REPO = Path(__file__).resolve().parents[3]


def test_jede_meldung_der_module_hat_englisch():
    # `server/` laeuft auf dem Server von Libre Workspace, nicht in Django.
    found = [p for p in problems(REPO / "modules", REPO / "products") if "/server/" not in p]
    assert found == []


def test_der_katalog_eines_moduls_gilt_zur_laufzeit():
    """Der Core findet `messages.py` der Module ueber die App-Liste - ohne sie beim Namen zu kennen."""
    from django.utils import translation

    from core.backend.i18n import tr

    with translation.override("en"):
        assert tr("Vor- oder Nachname fehlt.") == "First or last name is missing."
        assert tr("Ticket und Projekt gehören zu verschiedenen Organisationen.").startswith("Ticket and project")
