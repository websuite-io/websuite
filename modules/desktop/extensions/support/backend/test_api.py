"""Links und Support in der Kopfzeile."""

import pytest
from django.contrib.auth import get_user_model

URL = "/api/desktop/footer"


@pytest.fixture
def anmelden(client, db):
    def als(staff: bool):
        get_user_model().objects.create_user("x", password="geheim123", is_staff=staff)
        client.login(username="x", password="geheim123")
        return client

    return als


def speichern(client, body):
    return client.put(URL, body, content_type="application/json")


def test_abgemeldet_kein_zugang(client, db):
    assert client.get(URL).status_code == 401


def test_leer_am_anfang(anmelden):
    body = anmelden(False).get(URL).json()
    assert body["links"] == []
    assert body["support"]["email"] == ""
    assert body["can_edit"] is False


def test_nur_administratoren_aendern(anmelden):
    antwort = speichern(anmelden(False), {"links": [{"label": "Hilfe", "url": "https://x.de"}]})
    assert antwort.status_code == 403


def test_speichern_und_lesen(anmelden):
    client = anmelden(True)
    antwort = speichern(
        client,
        {
            "links": [
                {"label": " Impressum ", "url": "https://openmoto.de/impressum"},
                {"label": "Handbuch", "url": "/docs"},
                {"label": "Anrufen", "url": "tel:+49301234"},
            ],
            "support": {"label": "OpenMoto", "contact": "Dustin", "email": "hilfe@openmoto.de",
                        "phone": "+49 30 1234", "hours": "Mo–Fr 9–17", "url": "https://openmoto.de"},
        },
    )
    assert antwort.status_code == 200
    body = client.get(URL).json()
    assert [l["label"] for l in body["links"]] == ["Impressum", "Handbuch", "Anrufen"]
    assert body["support"]["contact"] == "Dustin"
    assert body["can_edit"] is True


@pytest.mark.parametrize("url", ["javascript:alert(1)", "//fremd.de/x", "data:text/html,x", "ftp://x"])
def test_unsichere_adressen_abgelehnt(anmelden, url):
    antwort = speichern(anmelden(True), {"links": [{"label": "X", "url": url}]})
    assert antwort.status_code == 422


def test_support_adresse_wird_geprueft(anmelden):
    antwort = speichern(anmelden(True), {"support": {"url": "javascript:alert(1)"}})
    assert antwort.status_code == 422


def test_link_ohne_text_abgelehnt(anmelden):
    antwort = speichern(anmelden(True), {"links": [{"label": " ", "url": "https://x.de"}]})
    assert antwort.status_code == 422


def test_hoechstens_zwanzig_links(anmelden):
    links = [{"label": f"L{i}", "url": "https://x.de"} for i in range(21)]
    assert speichern(anmelden(True), {"links": links}).status_code == 422


def test_es_bleibt_eine_zeile(anmelden):
    from .models import Footer

    client = anmelden(True)
    speichern(client, {"links": []})
    speichern(client, {"links": [{"label": "A", "url": "https://a.de"}]})
    assert Footer.objects.count() == 1


def test_tabelle_bleibt_und_aus_heisst_aus(anmelden, settings):
    """Dieselbe Tabelle wie vorher; abgeschaltet antwortet die Adresse nicht mehr."""
    from core.backend.registry.state import ModuleState, write_state

    from .models import Footer

    assert (Footer._meta.db_table, Footer._meta.app_label) == ("desktop_footer", "desktop_support")
    client = anmelden(False)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"desktop.support"})))
    assert client.get(URL).status_code == 404
