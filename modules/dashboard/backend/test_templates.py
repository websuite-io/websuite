"""
Vorlagen für Seiten (Dashboard 0.4): anlegen, prüfen, mit Gruppen teilen, Vorgabe je Gruppe.

Geteilt wird nur über den Baustein des Core (`core.Share`, `/api/shares/…`) - hier wird geprüft, dass
die Tabelle ihn richtig nutzt: ohne Freigabe sieht niemand eine fremde Vorlage, mit Freigabe sieht die
Gruppe sie, ändern nur mit `write`, löschen nur der Besitzer. Die Vorgabe (`default_since`) setzt nur,
wer das Recht `dashboard.vorgabe` hat - über `/api/db` wie über eine Sicherung.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from ninja.errors import HttpError

from core.backend.platform.models import Share

from .models import BoardTemplate

URL = "/api/db/dashboard_templates"
WIDGETS = [{"id": "w-1", "type": "dashboard.clock", "w": 3, "h": 2}]


@pytest.fixture
def team(db):
    User = get_user_model()
    vertrieb = Group.objects.create(name="Vertrieb")
    chef = User.objects.create_user("chef", password="geheim123", is_staff=True)
    anna = User.objects.create_user("anna", password="geheim123")
    ben = User.objects.create_user("ben", password="geheim123")
    cleo = User.objects.create_user("cleo", password="geheim123")
    for user in (chef, anna, ben):
        user.groups.add(vertrieb)
    return chef, anna, ben, cleo


def login(client, name):
    client.logout()
    assert client.login(username=name, password="geheim123")


def post(client, body):
    return client.post(URL, data=json.dumps(body), content_type="application/json")


def patch(client, pk, body):
    return client.patch(f"{URL}?id=eq.{pk}", data=json.dumps(body), content_type="application/json")


def names(client):
    response = client.get(f"{URL}?order=name")
    assert response.status_code == 200
    return [row["name"] for row in response.json()]


def test_anlegen_und_pruefen(client, team):
    login(client, "anna")
    assert post(client, {"name": "Vertrieb", "widgets": WIDGETS}).status_code in (200, 201)
    assert names(client) == ["Vertrieb"]
    # Dieselben Grenzen wie die Anordnung: kein `javascript:`, kein unbekannter Typ, ein Name.
    bad = [{"id": "w-2", "type": "dashboard.link", "w": 2, "h": 1, "config": {"url": "javascript:alert(1)"}}]
    assert post(client, {"name": "Böse", "widgets": bad}).status_code == 400
    assert post(client, {"name": "Typ", "widgets": [{"id": "w", "type": "<script>", "w": 1, "h": 1}]}).status_code == 400
    assert post(client, {"name": "  ", "widgets": WIDGETS}).status_code == 400
    assert post(client, {"name": "Viele", "widgets": [dict(WIDGETS[0], id=f"w-{i}") for i in range(61)]}).status_code == 400
    assert names(client) == ["Vertrieb"]


def test_ohne_freigabe_sieht_niemand_fremde_vorlagen(client, team):
    _, anna, _, _ = team
    BoardTemplate.objects.create(user=anna, name="Annas Seite", widgets=WIDGETS)
    login(client, "ben")
    assert names(client) == []
    login(client, "cleo")
    assert names(client) == []


def test_teilen_mit_der_gruppe_ueber_den_baustein_des_core(client, team):
    _, anna, _, _ = team
    template = BoardTemplate.objects.create(user=anna, name="Annas Seite", widgets=WIDGETS)
    login(client, "anna")
    response = client.put(f"/api/shares/dashboard_templates/{template.pk}",
                          data=json.dumps({"shares": [{"group": "Vertrieb", "level": "read"}]}),
                          content_type="application/json")
    assert response.status_code == 200
    login(client, "ben")
    rows = client.get(URL).json()
    assert [(r["name"], r["share_level"], r["owner_name"]) for r in rows] == [("Annas Seite", "read", "anna")]
    # Lesen heisst lesen: nicht ändern, nicht löschen, nicht weiter teilen (der Filter trifft keine Zeile).
    patch(client, template.pk, {"name": "Bens Seite"})
    client.delete(f"{URL}?id=eq.{template.pk}")
    assert BoardTemplate.objects.filter(pk=template.pk, name="Annas Seite").exists()
    assert client.put(f"/api/shares/dashboard_templates/{template.pk}", data=json.dumps({"shares": []}),
                      content_type="application/json").status_code in (403, 404)
    login(client, "cleo")
    assert names(client) == []


def test_bearbeiten_mit_write_prueft_wie_der_besitzer(client, team):
    _, anna, _, _ = team
    template = BoardTemplate.objects.create(user=anna, name="Annas Seite", widgets=WIDGETS)
    Share.objects.create(table="dashboard_templates", row_id=template.pk, group="Vertrieb",
                         level=Share.WRITE)
    login(client, "ben")
    assert patch(client, template.pk, {"name": "Gemeinsam"}).status_code == 200
    bad = [{"id": "w-2", "type": "dashboard.link", "w": 2, "h": 1, "config": {"url": "data:text/html,x"}}]
    assert patch(client, template.pk, {"widgets": bad}).status_code == 400
    template.refresh_from_db()
    assert template.name == "Gemeinsam" and template.widgets == WIDGETS


def test_vorgabe_nur_mit_recht(client, team, settings):
    from core.backend.registry.rights import write_rights

    login(client, "anna")
    response = post(client, {"name": "Vorgabe", "widgets": WIDGETS, "default_since": "2026-10-30T10:00:00Z"})
    assert response.status_code == 403
    assert not BoardTemplate.objects.exists()
    # Mit dem Recht (vergeben unter Einstellungen → Gruppen) geht es - wie für Administratoren.
    write_rights(settings.DATA_DIR, {"users": {"anna": ["dashboard.vorgabe"]}})
    assert post(client, {"name": "Vorgabe", "widgets": WIDGETS, "default_since": "2026-10-30T10:00:00Z"}).status_code in (200, 201)
    login(client, "chef")
    assert post(client, {"name": "Chef", "widgets": WIDGETS, "default_since": "2026-10-30T11:00:00Z"}).status_code in (200, 201)


def test_mitglied_mit_write_setzt_keine_vorgabe(client, team):
    chef, _, _, _ = team
    template = BoardTemplate.objects.create(user=chef, name="Start", widgets=WIDGETS)
    Share.objects.create(table="dashboard_templates", row_id=template.pk, group="Vertrieb",
                         level=Share.WRITE)
    login(client, "ben")
    assert patch(client, template.pk, {"default_since": "2026-10-30T10:00:00Z"}).status_code == 403
    template.refresh_from_db()
    assert template.default_since is None


def test_sicherung_nimmt_eigene_vorlagen_und_prueft_die_vorgabe(team):
    from core.backend.platform.backup import restore_atomically

    _, anna, ben, _ = team
    BoardTemplate.objects.create(user=anna, name="Annas Seite", widgets=WIDGETS)
    # Ohne Recht keine Vorgabe aus einer Datei - die ganze Sicherung wird abgelehnt.
    data = {"dashboard_templates": [{"name": "Vorgabe", "widgets": WIDGETS, "default_since": "2026-10-30T10:00:00Z"}]}
    with pytest.raises(HttpError):
        restore_atomically(ben, data, None)
    assert not BoardTemplate.objects.filter(user=ben).exists()
    # Eine leere Vorgabe zählt nicht; die Vorlage kommt an, geprüft wie über `/api/db`.
    data = {"dashboard_templates": [{"name": "Bens Seite", "widgets": WIDGETS, "default_since": None}]}
    assert restore_atomically(ben, data, None)["dashboard_templates"] == 1
    bad = {"dashboard_templates": [{"name": "Böse", "widgets": [{"id": "w", "type": "dashboard.link", "w": 2, "h": 1,
                                                                   "config": {"url": "javascript:x"}}]}]}
    with pytest.raises(Exception):
        restore_atomically(ben, bad, None)
    assert list(BoardTemplate.objects.filter(user=ben).values_list("name", flat=True)) == ["Bens Seite"]


def test_suche_findet_eigene_und_geteilte(team):
    from .templates import search

    _, anna, ben, cleo = team
    template = BoardTemplate.objects.create(user=anna, name="Vertrieb Start", widgets=WIDGETS)
    assert [hit["title"] for hit in search(anna, "vertrieb", 5)] == ["Vertrieb Start"]
    assert search(ben, "vertrieb", 5) == []
    Share.objects.create(table="dashboard_templates", row_id=template.pk, group="Vertrieb",
                         level=Share.READ)
    assert search(ben, "vertrieb", 5)[0]["href"] == f"/dashboard?vorlage={template.pk}"
    assert search(cleo, "vertrieb", 5) == []


def test_aus_heisst_aus_ohne_dashboard_keine_vorlagen(client, team, settings):
    from core.backend.registry.state import ModuleState, write_state

    login(client, "anna")
    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard"}), frozenset()))
    assert client.get(URL).status_code == 404
