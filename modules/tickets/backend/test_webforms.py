"""Anfragen aus dem Formular der Webseite werden Tickets - zugeordnet, signiert, nur einmal."""

import hashlib
import hmac
import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from .models import Ticket, TicketForm


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def formular(db):
    return TicketForm.objects.create(name="Support", priority="high")


@pytest.fixture
def kunde(db):
    user = get_user_model().objects.create_user("anna")
    org = apps.get_model("crm", "Organization").objects.create(user=user, name="Acme")
    contact = apps.get_model("crm", "Contact").objects.create(user=user, organization=org, first_name="Eva",
                                                              last_name="Muster", email="eva@acme.de")
    return org, contact


def einsenden(client, form, payload, **headers):
    return client.post(f"/api/tickets/hook/{form.token}", data=json.dumps(payload), content_type="application/json", **headers)


def opnform(values: dict, submission_id=None) -> dict:
    data = {f"f{i}": {"name": name, "value": value} for i, (name, value) in enumerate(values.items())}
    return {"form_title": "Support", "data": data, **({"submission_id": submission_id} if submission_id else {})}


def test_bekannter_kontakt_wird_nur_genannt(client, formular, kunde):
    """Die E-Mail eines Formulars kann jeder eintragen: kein Ticket im Portal des Kunden, keine Nummer (Ticket 1.0)."""
    antwort = einsenden(client, formular, opnform({"E-Mail": "EVA@acme.de", "Betreff": "Login geht nicht",
                                                  "Nachricht": "Seit heute früh.", "Browser": "Firefox"}))
    assert antwort.status_code == 200, antwort.content
    assert antwort.json() == {"created": True}
    ticket = Ticket.objects.get()
    assert (ticket.title, ticket.priority) == ("Login geht nicht", "high")
    assert ticket.organization_id is None and ticket.contact_id is None
    assert "Seit heute früh." in ticket.description and "Browser: Firefox" in ticket.description
    assert "Im CRM: Eva Muster, Acme" in ticket.description
    formular.refresh_from_db()
    assert formular.received_count == 1 and formular.last_error == ""


def test_ohne_geheimnis_gebremst(client, formular, db, monkeypatch):
    from . import webforms

    monkeypatch.setattr(webforms, "HOOK_LIMIT", 2)
    codes = [einsenden(client, formular, opnform({"Nachricht": f"Hallo {i}"})).status_code for i in range(3)]
    assert codes == [200, 200, 429] and Ticket.objects.count() == 2


def test_unbekannt_ohne_organisation_mit_absender(client, formular, db):
    einsenden(client, formular, opnform({"Name": "Max Neu", "E-Mail": "max@neu.de", "Nachricht": "Bitte Rückruf"}))
    ticket = Ticket.objects.get()
    assert ticket.organization_id is None and ticket.title == "Bitte Rückruf"
    assert "Name: Max Neu" in ticket.description and "E-Mail: max@neu.de" in ticket.description
    angelegt = ticket.events.get(kind="created")
    assert angelegt.author_name == "Max Neu" and angelegt.from_customer and angelegt.source == ""


def test_dieselbe_einsendung_nur_einmal(client, formular, db):
    for _ in range(2):
        assert einsenden(client, formular, opnform({"Nachricht": "Hallo"}, submission_id=42)).status_code == 200
    assert Ticket.objects.count() == 1


def test_signatur_und_unbekannte_adresse(client, formular, db):
    formular.secret = "geheim"
    formular.save()
    payload = opnform({"Nachricht": "Hallo"})
    assert einsenden(client, formular, payload).status_code == 401
    body = json.dumps(payload).encode()
    signatur = "sha256=" + hmac.new(b"geheim", body, hashlib.sha256).hexdigest()
    ok = client.post(f"/api/tickets/hook/{formular.token}", data=body, content_type="application/json",
                     HTTP_X_WEBHOOK_SIGNATURE=signatur)
    assert ok.status_code == 200
    assert client.post("/api/tickets/hook/falsch", data=body, content_type="application/json").status_code == 404


def test_leere_einsendung_abgelehnt(client, formular, db):
    assert einsenden(client, formular, opnform({"Browser": "Firefox"})).status_code == 400
    formular.refresh_from_db()
    assert formular.last_error and not Ticket.objects.exists()


def test_verwalten_nur_admins(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/tickets/webforms/forms").status_code == 403
    assert client.login(username="chef", password="geheim123")
    neu = client.post("/api/tickets/webforms/forms", data=json.dumps({"name": "Kontakt"}), content_type="application/json").json()
    assert neu["webhook_url"].endswith("/api/tickets/hook/" + TicketForm.objects.get().token)
    alt = neu["webhook_url"]
    assert client.post(f"/api/tickets/webforms/forms/{neu['id']}/token").json()["webhook_url"] != alt


def test_verschachtelte_listen_kosten_keine_rechenzeit(client, formular, db):
    """Eine Einsendung mit tief verschachtelten Listen kommt sofort zurück (Ticket 1.0)."""
    import time

    wert = "x"
    for _ in range(25):  # vorher: Rechenzeit verdoppelt je Ebene - 25 Ebenen rund zehn Sekunden
        wert = [wert]
    start = time.perf_counter()
    antwort = einsenden(client, formular, {"submission": {"Nachricht": "Hallo", "Auswahl": wert}})
    assert time.perf_counter() - start < 2
    assert antwort.status_code == 200
    from core.backend.platform.webforms import text

    assert text(["a", ["b"], {"c": 1}, None, " d "]) == "a, d"


def test_zu_tiefes_json_ist_kein_absturz(client, formular, db):
    body = "[" * 200_000 + "]" * 200_000
    antwort = client.post(f"/api/tickets/hook/{formular.token}", data=body, content_type="application/json")
    assert antwort.status_code == 400


def test_verwalten_nur_mit_sitzung_und_frisch(client, db):
    """Eine Formular-Adresse ist ein Eingang ohne Anmeldung: nie per Schlüssel, Anlegen frisch (Ticket 1.0)."""
    from core.backend.accounts.reauth import SESSION_KEY
    from core.backend.platform.access import session_only_paths

    assert "/api/tickets/webforms" in session_only_paths()
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    form = TicketForm.objects.create(name="Alt")
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    for antwort in (
        client.post("/api/tickets/webforms/forms", data=json.dumps({"name": "Neu"}), content_type="application/json"),
        client.post(f"/api/tickets/webforms/forms/{form.pk}/token"),
        client.patch(f"/api/tickets/webforms/forms/{form.pk}", data=json.dumps({"secret": "x"}), content_type="application/json"),
        client.delete(f"/api/tickets/webforms/forms/{form.pk}"),
    ):
        assert antwort.status_code == 403 and antwort.json().get("code") == "reauth_required"
    # Den Namen ändern geht ohne frische Anmeldung.
    assert client.patch(f"/api/tickets/webforms/forms/{form.pk}", data=json.dumps({"name": "Kontakt"}),
                        content_type="application/json").status_code == 200
    assert TicketForm.objects.get().name == "Kontakt" and not TicketForm.objects.get().secret
