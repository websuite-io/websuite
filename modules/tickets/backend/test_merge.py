"""
Tickets zusammenfuehren (Ticket 0.6): was mitzieht, alte Nummern, Rechte und Grenzen - nach den
Lehren aus dem Zusammenfuehren im CRM.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database.actor import acting_as
from core.backend.platform.models import CompanyMember, PortalAccount

from .api import add_comment
from .models import Ticket, TicketAlias, TicketAttachment, TicketEvent
from .test_team import PASSWORD, Organization, login, ohne_projekte, send, welt  # noqa: F401 - Fixtures


@pytest.fixture
def paar(welt):
    anna = welt["anna"]
    with acting_as(anna):
        quelle = Ticket.objects.create(user=anna, title="Drucker (doppelt)", description="Zweite Mail", organization=welt["acme"])
    add_comment(quelle, anna, "Interne Notiz an der Quelle")
    add_comment(quelle, anna, "Antwort an den Kunden", public=True)
    return {**welt, "quelle": quelle, "ziel": welt["ticket"]}


def ids(paar, **extra):
    return {"source_id": str(paar["quelle"].pk), "target_id": str(paar["ziel"].pk), **extra}


def test_vorschau_und_zusammenfuehren(client, paar):
    login(client, paar["anna"])
    preview = send(client, "post", "/api/tickets/merge/preview", ids(paar)).json()
    assert preview["blocked"] == [] and preview["portal"] is False
    assert preview["moves"]["events"] == 3 and preview["target"]["number"] == paar["ziel"].display_id
    old_number = paar["quelle"].display_id
    assert send(client, "post", "/api/tickets/merge", ids(paar)).status_code == 400  # ohne confirm
    response = send(client, "post", "/api/tickets/merge", ids(paar, confirm=True))
    assert response.status_code == 200, response.content
    assert not Ticket.objects.filter(pk=paar["quelle"].pk).exists()
    events = TicketEvent.objects.filter(ticket=paar["ziel"])
    assert events.filter(merged_from=old_number).count() == 4  # drei verschoben + „zusammengefuehrt“
    merged = events.get(kind=TicketEvent.MERGED)
    assert "Zweite Mail" in merged.body and merged.public is False and not merged.visible_to_customer
    # Alte Kennung und alte Nummer fuehren zum Ziel.
    for value in (paar["quelle"].pk, old_number):
        assert client.get(f"/api/tickets/resolve/{value}").json() == {"ticket_id": str(paar["ziel"].pk)}
    # Noch einmal: die Quelle gibt es nicht mehr.
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 404


def test_anhaenge_ziehen_mit(client, paar):
    from .attachments import store

    created = paar["quelle"].events.get(kind=TicketEvent.CREATED)
    store(paar["quelle"], created, SimpleUploadedFile("a.txt", b"hallo"), paar["anna"])
    login(client, paar["anna"])
    send(client, "post", "/api/tickets/merge", ids(paar, confirm=True))
    assert TicketAttachment.objects.get().ticket_id == paar["ziel"].pk
    # Neue Anhaenge ohne Eintrag kommen an das „angelegt“ des Ziels, nicht an das der Quelle.
    upload = client.post(f"/api/tickets/{paar['ziel'].pk}/attachments", {"files": [SimpleUploadedFile("b.txt", b"x")]})
    assert upload.status_code == 200
    event = TicketAttachment.objects.get(name="b.txt").event
    assert event.kind == TicketEvent.CREATED and event.merged_from == ""


def test_verschiedene_organisationen_und_unternehmen(client, paar):
    login(client, paar["anna"])
    with acting_as(paar["anna"]):
        other = Organization.objects.create(user=paar["anna"], name="Andere", company=paar["erste"])
        fremd = Ticket.objects.create(user=paar["anna"], title="Andere", organization=other)
    preview = send(client, "post", "/api/tickets/merge/preview", ids(paar, source_id=str(fremd.pk))).json()
    assert preview["blocked"]
    assert send(client, "post", "/api/tickets/merge", ids(paar, source_id=str(fremd.pk), confirm=True)).status_code == 400
    # Ein Ticket eines anderen Unternehmens gibt es fuer anna nicht.
    assert send(client, "post", "/api/tickets/merge/preview", ids(paar, source_id=str(paar["fremd"].pk))).status_code == 404
    # Auch wer beide Unternehmen sieht, fuehrt sie nicht zusammen.
    login(client, paar["chefin"])
    response = send(client, "post", "/api/tickets/merge", ids(paar, source_id=str(paar["fremd"].pk), confirm=True))
    assert response.status_code == 400
    assert Ticket.objects.filter(pk=paar["fremd"].pk).exists()


def test_ohne_organisation_braucht_bestaetigung_fuers_portal(client, paar):
    with acting_as(paar["anna"]):
        lose = Ticket.objects.create(user=paar["anna"], title="Ohne Organisation")
    add_comment(lose, paar["anna"], "Antwort an jemanden", public=True)
    login(client, paar["anna"])
    body = ids(paar, source_id=str(lose.pk), confirm=True)
    assert send(client, "post", "/api/tickets/merge/preview", body).json()["portal"] is True
    assert send(client, "post", "/api/tickets/merge", body).status_code == 400
    assert send(client, "post", "/api/tickets/merge", {**body, "confirm_portal": True}).status_code == 200


def test_immer_frisch_angemeldet(client, paar):
    login(client, paar["anna"])
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = send(client, "post", "/api/tickets/merge", ids(paar, confirm=True))
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"
    assert Ticket.objects.filter(pk=paar["quelle"].pk).exists()


def test_nie_mit_schluessel_und_nicht_in_der_demo(client, paar, monkeypatch):
    from django.test import RequestFactory

    from core.backend.platform import demo_gate
    from core.backend.platform.access import ApiKeyAuth, digest, new_secret, session_only_paths
    from core.backend.platform.models import ApiKey

    secret = new_secret()
    ApiKey.objects.create(user=paar["anna"], name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    for path in ("/api/tickets/merge", "/api/tickets/merge/preview"):
        assert path.startswith(session_only_paths())
        assert ApiKeyAuth().authenticate(RequestFactory().post(path), secret) is None
    client.logout()
    response = client.post("/api/tickets/merge", data=json.dumps(ids(paar, confirm=True)), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)
    login(client, paar["anna"])
    monkeypatch.setattr(demo_gate, "demo_locked", lambda user: True)
    for path in ("/api/tickets/merge/preview", "/api/tickets/merge"):
        response = send(client, "post", path, ids(paar, confirm=True))
        assert response.status_code == 403 and response.json().get("demo") is True
    assert Ticket.objects.filter(pk=paar["quelle"].pk).exists()


def test_nicht_per_mcp(paar):
    from .mcp_tools import TOOLS

    assert not any("merge" in getattr(tool, "name", str(tool)).lower() or "zusammen" in str(tool).lower() for tool in TOOLS)


def test_ohne_schreibrecht_und_als_kunde_nicht(client, paar, settings):
    from core.backend.registry.access import write_access

    login(client, paar["kunde"])
    assert send(client, "post", "/api/tickets/merge/preview", ids(paar)).status_code in (401, 403, 404)
    # Ohne Schreibrecht an den Tickets (nur Lesen fuer die Gruppe „vertrieb“) - nichts.
    write_access(settings.DATA_DIR, {"tickets": ("vertrieb",)})
    login(client, paar["anna"])
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code in (403, 404)
    assert Ticket.objects.filter(pk=paar["quelle"].pk).exists()


def test_bremse(client, paar, monkeypatch):
    from . import api

    monkeypatch.setattr(api, "MERGE_LIMIT", 0)
    login(client, paar["anna"])
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 429


def test_aus_einem_anderen_system_haelt_an(client, paar):
    Ticket.objects.filter(pk=paar["quelle"].pk).update(external_source="helpdesk", external_id="HD-1")
    login(client, paar["anna"])
    assert send(client, "post", "/api/tickets/merge/preview", ids(paar)).json()["blocked"]
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 400


def test_herkunft_fuehrt_zum_ziel(client, paar):
    from modules.tickets.public import upsert_external_ticket

    Ticket.objects.filter(pk=paar["quelle"].pk).update(external_source="webform", external_id="f:1")
    login(client, paar["anna"])
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 200
    again = upsert_external_ticket("webform", "f:1", organization_id=None, title="Neu?", description="", status="open")
    assert again == {"id": str(paar["ziel"].pk), "created": False, "changed": False, "skipped": False}
    assert TicketAlias.objects.get().external_id == "f:1"
    assert Ticket.objects.get(pk=paar["ziel"].pk).title == "Drucker"


# --- Sicherheits-Review Ticket 0.6 ------------------------------------------------------------


def test_formular_nennt_nach_dem_zusammenfuehren_nicht_das_ziel(client, paar):
    """Die oeffentliche Adresse eines Formulars nennt keine Nummer - schon gar nicht die des Ziels (Ticket 1.0)."""
    from .models import TicketForm

    form = TicketForm.objects.create(name="Kontakt", company=paar["erste"])
    Ticket.objects.filter(pk=paar["quelle"].pk).update(external_source="webform", external_id=f"{form.id}:s1")
    old = paar["quelle"].display_id
    login(client, paar["anna"])
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 200
    client.logout()
    response = client.post(f"/api/tickets/hook/{form.token}", data=json.dumps({"submission_id": "s1", "data": {"f0": {"name": "Nachricht", "value": "x"}}}),
                           content_type="application/json")
    assert response.status_code == 200
    assert response.json() == {"created": False}
    assert old not in response.content.decode() and paar["ziel"].display_id not in response.content.decode()


def test_zusatzfelder_gehen_nicht_still_verloren(client, paar):
    login(client, paar["chefin"])
    created = send(client, "post", "/api/custom-fields", {"table": "tickets_tickets", "label_de": "Vertrag", "name": "x_vertrag", "kind": "text"})
    assert created.status_code == 200, created.content
    login(client, paar["anna"])
    patch = send(client, "patch", f"/api/db/tickets_tickets?id=eq.{paar['quelle'].pk}", {"x_vertrag": "V-17"})
    assert patch.status_code == 200, patch.content
    assert send(client, "post", "/api/tickets/merge/preview", ids(paar)).json()["lost"] == ["custom_fields"]
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 400
    assert Ticket.objects.filter(pk=paar["quelle"].pk).exists()
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True, confirm_loss=True)).status_code == 200


def test_alte_nummer_fuehrt_nur_zu_sichtbaren(client, paar):
    """Eine Nummer kann es in zwei Unternehmen gegeben haben - die Weiterleitung nimmt das sichtbare Ziel."""
    login(client, paar["anna"])
    old = paar["quelle"].display_id
    assert send(client, "post", "/api/tickets/merge", ids(paar, confirm=True)).status_code == 200
    # Spaeter dieselbe Nummer bei OpenMoto, ebenfalls zusammengefuehrt.
    TicketAlias.objects.create(old_id="00000000-0000-0000-0000-00000000abcd", display_id=old, target=paar["fremd"])
    assert client.get(f"/api/tickets/resolve/{old}").json() == {"ticket_id": str(paar["ziel"].pk)}
    login(client, paar["cora"])
    assert client.get(f"/api/tickets/resolve/{old}").json() == {"ticket_id": str(paar["fremd"].pk)}
