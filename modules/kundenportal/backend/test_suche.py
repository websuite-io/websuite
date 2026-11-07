"""Suche in Anliegen (Kunden-Portal 1.0): Betreff, Text, Nummer, öffentlicher Verlauf - nie Internes, nie Fremdes."""

from .test_portal import kunde, welt  # noqa: F401 - die Welt der Portal-Tests


def titles(client, query="", state=""):
    response = client.get("/api/portal/tickets", {"q": query, "state": state})
    assert response.status_code == 200, response.content
    return sorted(t["title"] for t in response.json()["tickets"])


def test_findet_betreff_und_oeffentliche_antwort(kunde, welt):
    assert titles(kunde, "druck") == ["Drucker"]
    assert titles(kunde, "Toner bestellt") == ["Drucker"]
    assert titles(kunde, welt["eigenes"].display_id) == ["Drucker"]


def test_interne_notiz_findet_nichts(kunde, welt):
    assert titles(kunde, "schwierig") == []


def test_fremde_organisation_findet_nichts(kunde, welt):
    assert titles(kunde, "Geheim") == []
    assert titles(kunde, welt["fremdes"].display_id) == []


def test_alle_woerter_und_stand(kunde, welt):
    assert titles(kunde, "Drucker Rakete") == []
    assert titles(kunde, state="open") == ["Drucker"]
    assert titles(kunde, state="done") == []
    assert titles(kunde, state="quatsch") == ["Drucker"]


def test_suche_folgt_den_rechten_des_zugangs(kunde, welt):
    """Ein Zugang, der nur ausgewählte Projekte sieht, findet Anliegen ohne Projekt nicht - auch nicht per Suche."""
    from core.backend.platform.models import PortalAccount

    from .access import access_of

    account = PortalAccount.objects.get(user__username="kunde")
    access = access_of(account)
    access.admin, access.all_projects, access.project_ids = False, False, ["nirgends"]
    access.save()
    assert titles(kunde, "Drucker") == []
