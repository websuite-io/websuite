"""
Suche über alle Module (Leistungen 1.0): Leistungen und Produkte - je Unternehmen wie `/api/db`, nichts ohne
Freigabe des Moduls.
"""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client

from core.backend.registry.access import write_access

from .models import Service
from .test_unternehmen import PASSWORD, welt  # noqa: F401 - die Welt der Unternehmen-Tests


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def treffer(username, q):
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    response = client.get("/api/search", {"q": q})
    assert response.status_code == 200, response.content
    return [(h["kind"], h["title"], h["href"], h.get("number", ""), h["detail"])
            for g in response.json()["groups"] if g["module"] == "leistungen" for h in g["hits"]]


def test_findet_leistung_nach_titel_organisation_und_produkt(welt):
    service = Service.objects.get(title="Hosting")
    erwartet = ("leistungen.search.service", "Hosting", f"/leistungen/leistung/{service.pk}",
                welt["acme"].display_id, "Acme")
    assert treffer("anna", "host") == [erwartet]
    assert treffer("anna", "acme") == [erwartet]
    # Nach dem Produkt: die Leistung und das Produkt selbst.
    assert treffer("anna", "Webseite") == [
        erwartet, ("leistungen.search.product", "Webseite", f"/leistungen/produkte?produkt={welt['produkt'].pk}",
                   welt["produkt"].display_id, "")]
    # Die Organisation auch so, wie ihre Nummer angezeigt wird (mit Strichen, wenn sie mehrere Glieder hat).
    from core.backend.database.numbers import format_number

    lesbar = format_number(welt["acme"].display_id)
    if "-" in lesbar:
        assert erwartet in treffer("anna", lesbar)


def test_fremdes_unternehmen_sieht_nur_den_katalog(welt):
    """Cora gehört zum anderen Unternehmen: die Leistung von Acme gibt es für sie nicht, der Katalog ist gemeinsam."""
    assert treffer("cora", "Hosting") == []
    assert [t[0] for t in treffer("cora", "Webseite")] == ["leistungen.search.product"]


def test_ohne_freigabe_des_moduls_nichts(welt, settings):
    get_user_model().objects.get(username="anna").groups.add(Group.objects.create(name="vertrieb"))
    write_access(settings.DATA_DIR, {"leistungen": ("buchhaltung",)})
    assert treffer("anna", "Hosting") == []
