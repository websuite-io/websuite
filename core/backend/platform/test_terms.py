"""Begriffe ueberschreiben (Core 1.3.4): lesen jeder, auch ohne Anmeldung und im Portal; schreiben nur Admins."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform import portal_gate
from core.backend.platform.access import session_only_paths
from core.backend.platform.models import TermOverride
from core.backend.platform.portal import create_portal_user

PASSWORD = "Richtig-2026-x"
URL = "/api/i18n/overrides"


def put(client, body):
    return client.put(URL, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def chefin(client, db):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    assert client.login(username="chefin", password=PASSWORD)
    return client


def test_admin_setzt_und_nimmt_zurueck(chefin):
    response = put(chefin, {"de": {"tickets.title": "Anliegen"}, "en": {"tickets.title": "Requests"}})
    assert response.status_code == 200, response.content
    assert response.json() == {"de": {"tickets.title": "Anliegen"}, "en": {"tickets.title": "Requests"}}
    # Leer oder null: zurueck auf den Katalog.
    response = put(chefin, {"de": {"tickets.title": None}, "en": {"tickets.title": "  "}})
    assert response.json() == {"de": {}, "en": {}}
    assert not TermOverride.objects.exists()


def test_nur_admins_schreiben(client, db):
    assert put(client, {"de": {"a.b": "x"}}).status_code in (401, 403)
    get_user_model().objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    assert put(client, {"de": {"a.b": "x"}}).status_code == 403
    assert not TermOverride.objects.exists()


def test_lesen_ohne_anmeldung(client, db):
    TermOverride.objects.create(key="auth.login.title", lang="de", text="Willkommen")
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json() == {"de": {"auth.login.title": "Willkommen"}, "en": {}}


def test_portal_sieht_die_begriffe(client, db):
    TermOverride.objects.create(key="kundenportal.tickets", lang="de", text="Tickets")
    create_portal_user(username="kunde", email="k@example.org", password=PASSWORD, module="kundenportal",
                       subject="org-1")
    response = client.post("/api/auth/login", data=json.dumps({"username": "kunde", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json()["de"] == {"kundenportal.tickets": "Tickets"}
    # Schreiben bleibt zu.
    assert put(client, {"de": {"kundenportal.tickets": "x"}}).status_code == 403
    assert not portal_gate.allowed_for_portal(URL, "PUT", "kundenportal")


@pytest.mark.parametrize("text", ["<b>Tickets</b>", "Tickets<script>alert(1)</script>", "</p>", "<!-- x -->"])
def test_kein_html(chefin, text):
    response = put(chefin, {"de": {"tickets.title": text}})
    assert response.status_code == 400
    assert not TermOverride.objects.exists()


def test_vergleich_ist_kein_html(chefin):
    assert put(chefin, {"de": {"x.y": "a < b"}}).status_code == 200


@pytest.mark.parametrize("body", [
    {"fr": {"a.b": "x"}},
    {"de": {"a b": "x"}},
    {"de": {"": "x"}},
    {"de": {"a.b": 5}},
    {"de": {"a.b": "x" * 2001}},
    {"de": {"a.b": "x\x00y"}},
    {"de": ["a.b"]},
])
def test_eingaben_geprueft_ganz_oder_gar_nicht(chefin, body):
    body = {**body, "en": {"gut.key": "gut"}}
    assert put(chefin, body).status_code == 400
    assert not TermOverride.objects.exists()


def test_nur_mit_sitzung():
    assert any("/api/i18n/overrides".startswith(p) for p in session_only_paths())


def test_sicherung_rundlauf(chefin):
    from core.backend.platform import backup

    put(chefin, {"de": {"tickets.title": "Anliegen"}, "en": {"tickets.title": "Requests"}})
    admin = get_user_model().objects.get(username="chefin")
    data = {}
    for name, table, queryset in backup.export_tables(admin):
        data[name] = [backup.row_to_dict(row, table) for row in queryset]
    assert data["term_overrides"] == [
        {"key": "tickets.title", "lang": "de", "text": "Anliegen"},
        {"key": "tickets.title", "lang": "en", "text": "Requests"},
    ]

    TermOverride.objects.all().delete()
    # Ein Konto ohne Adminrecht spielt keine Begriffe ein.
    team = get_user_model().objects.create_user("team")
    backup.restore_atomically(team, data, lambda path: None)
    assert not TermOverride.objects.exists()

    written = backup.restore_atomically(admin, data, lambda path: None, replace=True)
    assert written.get("Begriffe") == 2
    assert TermOverride.objects.get(key="tickets.title", lang="en").text == "Requests"

    # Auch die Sicherung prueft: HTML scheitert.
    data["term_overrides"][0]["text"] = "<img src=x>"
    with pytest.raises(ValueError):
        backup.restore_atomically(admin, data, lambda path: None)
