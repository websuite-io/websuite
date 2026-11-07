"""
Kundenansicht (Kunden-Portal 0.5): das Team sieht das Portal einer Organisation so, wie ihr Kunde es
sieht - nur lesen, nur mit Sitzung, nur mit den Rechten, die es im Team hat, und mit Protokoll.
"""

import json
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from core.backend.database.actor import acting_as
from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey, EventRecord, ModuleSettings
from core.backend.platform.portal import PREVIEW_KEY, PREVIEW_HOURS

PASSWORD = "ein-langes-Passwort-17"


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db):
    """Zwei Firmen mit je einem Anliegen; die Acme mit einem Portal-Zugang und einer Antwort des Teams."""
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    ben = User.objects.create_user("ben", password=PASSWORD, first_name="Ben")
    Organization = apps.get_model("crm", "Organization")
    Ticket = apps.get_model("tickets", "Ticket")
    acme = Organization.objects.create(user=admin, name="Acme")
    fremd = Organization.objects.create(user=admin, name="Fremd GmbH")
    with acting_as(ben):
        eigenes = Ticket.objects.create(user=ben, title="Drucker", organization=acme)
        fremdes = Ticket.objects.create(user=ben, title="Geheim", organization=fremd)
    apps.get_model("tickets", "TicketEvent").objects.create(ticket=eigenes, user=ben, kind="comment",
                                                            body="Toner ist bestellt", public=True)
    return {"admin": admin, "ben": ben, "acme": acme, "fremd": fremd, "eigenes": eigenes, "fremdes": fremdes}


@pytest.fixture
def ben(client, welt):
    assert client.login(username="ben", password=PASSWORD)
    return client


@pytest.fixture
def vorschau(ben, welt):
    response = post(ben, "/api/kundenportal/preview", {"organization_id": str(welt["acme"].id)})
    assert response.status_code == 200, response.content
    return ben


def test_ohne_vorschau_sieht_das_team_das_portal_nicht(ben):
    assert ben.get("/api/portal/tickets").status_code == 403


def test_vorschau_zeigt_genau_diese_organisation(vorschau, welt):
    me = vorschau.get("/api/portal/me").json()
    assert me["preview"] is True and me["organization"] == {"name": "Acme", "id": str(welt["acme"].id)}
    titles = [t["title"] for t in vorschau.get("/api/portal/tickets").json()["tickets"]]
    assert titles == ["Drucker"]
    assert vorschau.get(f"/api/portal/tickets/{welt['eigenes'].id}").status_code == 200
    assert vorschau.get(f"/api/portal/tickets/{welt['fremdes'].id}").status_code == 404
    assert vorschau.get("/api/auth/me").json()["preview"] == ["kundenportal"]


def test_in_der_vorschau_wird_nichts_geschrieben(vorschau, welt):
    ticket = welt["eigenes"].id
    Ticket = apps.get_model("tickets", "Ticket")
    before = (Ticket.objects.count(), apps.get_model("tickets", "TicketEvent").objects.count())
    attempts = [
        post(vorschau, "/api/portal/tickets", {"title": "Neu"}),
        post(vorschau, f"/api/portal/tickets/{ticket}/replies", {"body": "hallo"}),
        post(vorschau, f"/api/portal/tickets/{ticket}/resolve"),
        post(vorschau, f"/api/portal/tickets/{ticket}/cancel"),
        vorschau.post(f"/api/portal/tickets/{ticket}/attachments",
                      {"files": SimpleUploadedFile("a.txt", b"hallo", content_type="text/plain")}),
    ]
    for response in attempts:
        assert response.status_code == 403, response.content
        assert "nichts ändern" in response.json()["detail"]
    assert (Ticket.objects.count(), apps.get_model("tickets", "TicketEvent").objects.count()) == before
    assert Ticket.objects.get(pk=ticket).status != "done"


def test_oeffnen_markiert_nichts_als_gelesen(vorschau, welt):
    data = vorschau.get("/api/portal/tickets").json()
    assert data["unread"] == 0  # Gelesen ist je Zugang des Kunden - das Team ist keiner davon
    assert vorschau.get(f"/api/portal/tickets/{welt['eigenes'].id}").status_code == 200
    assert not ModuleSettings.objects.filter(module="kundenportal").exists()


def test_nur_mit_sitzung_nicht_mit_schluessel(welt):
    secret = new_secret()
    ApiKey.objects.create(user=welt["ben"], name="n8n", scope=ApiKey.WRITE, prefix=secret[:10], key_hash=digest(secret))
    client = Client(enforce_csrf_checks=True)
    response = client.post("/api/kundenportal/preview", data=json.dumps({"organization_id": str(welt["acme"].id)}),
                           content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)
    assert not EventRecord.objects.filter(kind="kundenportal.preview.opened").exists()


def test_schluessel_bekommt_die_vorschau_nicht(vorschau, welt):
    """Läuft eine Vorschau in der Sitzung, liefert das Portal einem Schlüssel desselben Kontos trotzdem nichts."""
    secret = new_secret()
    ApiKey.objects.create(user=welt["ben"], name="n8n", scope=ApiKey.READ, prefix=secret[:10], key_hash=digest(secret))
    response = Client().get("/api/portal/tickets", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)


def test_vorschau_nur_aus_der_sitzung(welt, rf):
    """Auch an einem Router, der Schlüssel annimmt: mit `api_key` an der Anfrage gilt keine Vorschau."""
    from core.backend.platform.portal import preview_subject

    request = rf.get("/api/portal/tickets")
    request.user = welt["ben"]
    request.session = {PREVIEW_KEY: {"kundenportal": {"subject": str(welt["acme"].id), "since": timezone.now().isoformat()}}}
    assert preview_subject(request, "kundenportal") == str(welt["acme"].id)
    request.api_key = object()
    assert preview_subject(request, "kundenportal") is None


def test_ein_portal_konto_oeffnet_keine_vorschau(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    response = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "kunde"})
    secret = response.json()["link"].split("#", 1)[1]
    client.logout()
    assert post(client, "/api/auth/link", {"secret": secret}).status_code == 200
    response = post(client, "/api/kundenportal/preview", {"organization_id": str(welt["fremd"].id)})
    assert response.status_code == 403
    # Und auch nicht am Tor vorbei: die Vorschau in seiner Sitzung zählt für ein Portal-Konto nicht.
    session = client.session
    session[PREVIEW_KEY] = {"kundenportal": {"subject": str(welt["fremd"].id), "since": timezone.now().isoformat()}}
    session.save()
    assert [t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]] == ["Drucker"]


def test_portal_konto_kann_start_preview_nicht_aufrufen(welt):
    from ninja.errors import HttpError

    from core.backend.platform.portal import create_portal_user, start_preview

    kunde = create_portal_user(username="k2", email="", password=None, module="kundenportal", subject=str(welt["acme"].id))

    class Anfrage:
        user = kunde
        session: dict = {}

    with pytest.raises(HttpError) as raised:
        start_preview(Anfrage(), "kundenportal", str(welt["fremd"].id))
    assert raised.value.status_code == 403


def test_unbekannte_organisation(ben):
    assert post(ben, "/api/kundenportal/preview", {"organization_id": "keine"}).status_code == 400
    assert ben.get("/api/portal/tickets").status_code == 403


def test_nach_dem_ende_kein_zugriff(vorschau, welt):
    assert vorschau.delete("/api/kundenportal/preview").status_code == 200
    assert vorschau.get("/api/portal/tickets").status_code == 403
    assert vorschau.get("/api/auth/me").json()["preview"] == []
    assert EventRecord.objects.filter(kind="kundenportal.preview.closed", actor=welt["ben"]).exists()


def test_nach_ablauf_kein_zugriff(vorschau):
    session = vorschau.session
    entry = session[PREVIEW_KEY]["kundenportal"]
    entry["since"] = (timezone.now() - timedelta(hours=PREVIEW_HOURS, minutes=1)).isoformat()
    session[PREVIEW_KEY] = {"kundenportal": entry}
    session.save()
    assert vorschau.get("/api/portal/tickets").status_code == 403
    assert vorschau.get("/api/auth/me").json()["preview"] == []


def test_das_oeffnen_steht_im_ereignisspeicher(vorschau, welt):
    event = EventRecord.objects.get(kind="kundenportal.preview.opened")
    assert event.actor == welt["ben"]
    assert event.subject_type == "crm.organization" and event.subject_id == str(welt["acme"].id)
    assert event.properties == {"organization": "Acme"}


def test_vorschau_zeigt_nur_was_das_team_sehen_darf(vorschau, monkeypatch):
    """Ohne Freigabe der Tickets im Team auch keine Anliegen in der Kundenansicht."""
    from core.backend.registry import access

    allowed = access.is_allowed
    monkeypatch.setattr(access, "is_allowed", lambda user, module: module != "tickets" and allowed(user, module))
    response = vorschau.get("/api/portal/tickets")
    assert response.status_code == 403
    assert vorschau.get("/api/portal/me").status_code == 200  # die Organisation bleibt sichtbar


def test_rechnungen_nur_mit_dem_recht(vorschau, client, welt):
    """Rechnungen zeigt die Vorschau nur, wer `erpnext.invoices` hat - wie in `modules/erpnext/`."""
    assert vorschau.get("/api/portal/invoices").status_code == 403
    vorschau.logout()
    assert client.login(username="chefin", password=PASSWORD)  # Administratoren haben alle Rechte
    assert post(client, "/api/kundenportal/preview", {"organization_id": str(welt["acme"].id)}).status_code == 200
    assert client.get("/api/portal/invoices").status_code == 200


def test_endpunkte_ohne_angabe_gibt_es_in_der_vorschau_nicht(vorschau, rf, welt):
    """Ein Portal-Endpunkt, der nicht sagt, was das Team braucht, bleibt in der Vorschau zu."""
    from ninja.errors import HttpError

    from core.backend.platform.portal import require_subject

    request = rf.get("/api/portal/neu")
    request.user = welt["ben"]
    request.session = vorschau.session
    with pytest.raises(HttpError) as raised:
        require_subject(request, "kundenportal")
    assert raised.value.status_code == 403
    assert require_subject(request, "kundenportal", preview_modules=("crm",)) == str(welt["acme"].id)
