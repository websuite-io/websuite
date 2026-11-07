"""
Ticket 0.7: Aufteilen, Massenaenderung, Zuteilen reihum und nach Organisation, eigene Textbausteine,
Sprache des Kontakts, Suche - je Unternehmen getrennt, nie im Portal, nie per Schluessel.
"""

import json

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.database.actor import acting_as
from core.backend.platform.models import UserSettings

from .api import add_comment
from .models import Ticket, TicketAttachment, TicketEvent, TicketNotifySettings, TicketRouting, TicketTemplates
from .test_team import Contact, Organization, login, ohne_projekte, send, welt  # noqa: F401 - Fixtures


@pytest.fixture
def gespraech(welt):
    """Am Ticket von Acme: eine Antwort an den Kunden, ein zweites Anliegen des Kunden, eine Notiz."""
    from .attachments import store

    ticket, anna = welt["ticket"], welt["anna"]
    erste = add_comment(ticket, anna, "Wir schauen uns den Drucker an.", public=True)
    zweite = TicketEvent.objects.create(ticket=ticket, kind=TicketEvent.COMMENT, body="Und der Scanner geht auch nicht.",
                                        public=True, from_customer=True, author_name="Eva")
    notiz = add_comment(ticket, anna, "Scanner ist ein eigenes Thema.")
    store(ticket, zweite, SimpleUploadedFile("scan.txt", b"kaputt"), anna)
    return {**welt, "erste": erste, "zweite": zweite, "notiz": notiz}


def split_body(data, *ids, **extra):
    return {"ticket_id": str(data["ticket"].pk), "event_ids": [str(i) for i in ids], **extra}


# --- Aufteilen ---------------------------------------------------------------------------


def test_aufteilen_nimmt_kommentare_und_anhaenge_mit(client, gespraech):
    g = gespraech
    login(client, g["anna"])
    body = split_body(g, g["zweite"].pk, g["notiz"].pk, title="Scanner geht nicht")
    preview = send(client, "post", "/api/tickets/split/preview", body).json()
    assert preview["blocked"] == [] and preview["moves"] == {"events": 2, "attachments": 1, "public": 1}
    assert preview["portal"] is True
    response = send(client, "post", "/api/tickets/split", body)
    assert response.status_code == 200, response.content
    neu = Ticket.objects.get(pk=response.json()["target"])
    alt = g["ticket"]
    assert neu.title == "Scanner geht nicht" and neu.organization_id == alt.organization_id
    assert neu.contact_id == alt.contact_id and str(neu.company_id) == str(alt.company_id)
    assert set(neu.events.filter(kind=TicketEvent.COMMENT).values_list("pk", flat=True)) == {g["zweite"].pk, g["notiz"].pk}
    assert list(alt.events.filter(kind=TicketEvent.COMMENT).values_list("pk", flat=True)) == [g["erste"].pk]
    assert TicketAttachment.objects.get().ticket_id == neu.pk
    # Verweis in beiden - nur fuer das Team.
    hin = alt.events.get(kind=TicketEvent.SPLIT)
    her = neu.events.get(kind=TicketEvent.SPLIT)
    assert hin.changes == {"split_to": [str(neu.pk), neu.display_id]}
    assert her.changes == {"split_from": [str(alt.pk), alt.display_id]}
    assert not hin.visible_to_customer and not her.visible_to_customer
    # „Angelegt“ steht vor den umgezogenen Kommentaren.
    kinds = list(neu.events.order_by("created_at", "kind").values_list("kind", flat=True))
    assert kinds[-2:] == [TicketEvent.COMMENT, TicketEvent.COMMENT]


def test_portal_sieht_im_neuen_ticket_nur_oeffentliches(client, gespraech):
    from modules.tickets.public import customer_ticket

    g = gespraech
    login(client, g["anna"])
    response = send(client, "post", "/api/tickets/split", split_body(g, g["zweite"].pk, g["notiz"].pk, title="Scanner"))
    neu = response.json()["target"]
    found = customer_ticket(g["acme"].pk, neu)
    text = json.dumps(found)
    assert "Scanner geht auch nicht" in text
    assert "eigenes Thema" not in text and "split" not in text
    alt = json.dumps(customer_ticket(g["acme"].pk, g["ticket"].pk))
    assert "Scanner" not in alt and "split" not in alt


def test_nur_kommentare_dieses_tickets(client, gespraech):
    g = gespraech
    login(client, g["anna"])
    created = g["ticket"].events.get(kind=TicketEvent.CREATED)
    assert send(client, "post", "/api/tickets/split/preview", split_body(g, created.pk)).json()["blocked"]
    assert send(client, "post", "/api/tickets/split", split_body(g, created.pk, title="x")).status_code == 400
    # Ein Kommentar eines anderen Tickets (auch eines fremden Unternehmens) - gibt es hier nicht.
    fremd = add_comment(g["fremd"], g["cora"], "Bei OM")
    assert send(client, "post", "/api/tickets/split", split_body(g, fremd.pk, title="x")).status_code == 400
    assert send(client, "post", "/api/tickets/split", split_body(g, title="x")).status_code == 400  # leer
    assert send(client, "post", "/api/tickets/split", split_body(g, "kein-uuid", title="x")).status_code == 400
    assert send(client, "post", "/api/tickets/split", split_body(g, g["zweite"].pk, title="  ")).status_code == 400
    assert TicketEvent.objects.get(pk=fremd.pk).ticket_id == g["fremd"].pk
    assert Ticket.objects.count() == 2


def test_fremdes_unternehmen_und_kunde_nicht(client, gespraech):
    g = gespraech
    fremd = add_comment(g["fremd"], g["cora"], "Bei OM")
    login(client, g["anna"])
    body = {"ticket_id": str(g["fremd"].pk), "event_ids": [str(fremd.pk)], "title": "x"}
    assert send(client, "post", "/api/tickets/split/preview", body).status_code == 404
    assert send(client, "post", "/api/tickets/split", body).status_code == 404
    login(client, g["kunde"])
    assert send(client, "post", "/api/tickets/split", split_body(g, g["zweite"].pk, title="x")).status_code in (401, 403, 404)
    assert Ticket.objects.count() == 2


def test_ohne_schreibrecht_nicht(client, gespraech, settings):
    from core.backend.registry.access import write_access

    write_access(settings.DATA_DIR, {"tickets": ("vertrieb",)})
    login(client, gespraech["anna"])
    response = send(client, "post", "/api/tickets/split", split_body(gespraech, gespraech["zweite"].pk, title="x"))
    assert response.status_code in (403, 404)


def test_aufteilen_nie_mit_schluessel_und_nicht_per_mcp(client, gespraech):
    from django.test import RequestFactory

    from core.backend.platform.access import ApiKeyAuth, digest, new_secret, session_only_paths
    from core.backend.platform.models import ApiKey

    from .mcp_tools import TOOLS

    secret = new_secret()
    ApiKey.objects.create(user=gespraech["anna"], name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY,
                          prefix=secret[:10], key_hash=digest(secret))
    for path in ("/api/tickets/split", "/api/tickets/split/preview"):
        assert path.startswith(session_only_paths())
        assert ApiKeyAuth().authenticate(RequestFactory().post(path), secret) is None
    client.logout()
    response = client.post("/api/tickets/split", data=json.dumps(split_body(gespraech, gespraech["zweite"].pk, title="x")),
                           content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)
    assert not any("split" in str(getattr(tool, "name", tool)).lower() for tool in TOOLS)


def test_aufteilen_gebremst_und_aus_anderem_system_nicht(client, gespraech, monkeypatch):
    from . import api

    login(client, gespraech["anna"])
    Ticket.objects.filter(pk=gespraech["ticket"].pk).update(external_source="helpdesk", external_id="HD-9")
    body = split_body(gespraech, gespraech["zweite"].pk, title="x")
    assert send(client, "post", "/api/tickets/split/preview", body).json()["blocked"]
    assert send(client, "post", "/api/tickets/split", body).status_code == 400
    monkeypatch.setattr(api, "SPLIT_LIMIT", 0)
    assert send(client, "post", "/api/tickets/split", body).status_code == 429


# --- Massenaenderung ---------------------------------------------------------------------


def test_massenaenderung_ueber_api_db(client, welt):
    anna = welt["anna"]
    with acting_as(anna):
        zweites = Ticket.objects.create(user=anna, title="Zweites", organization=welt["acme"])
    login(client, anna)
    ids = f"{welt['ticket'].pk},{zweites.pk}"
    response = client.patch(f"/api/db/tickets_tickets?id=in.({ids})", data=json.dumps({"status": "done", "priority": "high"}),
                            content_type="application/json")
    assert response.status_code == 200, response.content
    assert set(Ticket.objects.filter(pk__in=[welt["ticket"].pk, zweites.pk]).values_list("status", "priority")) == {("done", "high")}
    assert TicketEvent.objects.filter(kind=TicketEvent.STATUS_CHANGE, status_to="done").count() == 2


def test_massenaenderung_prueft_jedes_ticket(client, welt):
    """Zustaendig nur aus dem Team: passt es fuer eines nicht, aendert sich keines (eine Transaktion)."""
    chefin = welt["chefin"]
    login(client, chefin)
    ids = f"{welt['ticket'].pk},{welt['fremd'].pk}"
    # anna gehoert nicht zu OpenMoto - am Ticket von OM darf sie nicht zustaendig werden.
    response = client.patch(f"/api/db/tickets_tickets?id=in.({ids})", data=json.dumps({"assigned_to_id": welt["anna"].pk}),
                            content_type="application/json")
    assert response.status_code == 400
    assert not Ticket.objects.filter(assigned_to=welt["anna"]).exists()
    # Eine Kategorie, die es nur im ersten Unternehmen gibt, geht am Ticket von OM nicht.
    TicketRouting.objects.create(company=welt["erste"], categories=[{"key": "drucker", "label": "Drucker"}])
    response = client.patch(f"/api/db/tickets_tickets?id=in.({ids})", data=json.dumps({"category": "drucker"}),
                            content_type="application/json")
    assert response.status_code == 400
    assert not Ticket.objects.filter(category="drucker").exists()


def test_massenaenderung_sieht_nur_eigene_unternehmen(client, welt):
    login(client, welt["anna"])
    ids = f"{welt['ticket'].pk},{welt['fremd'].pk}"
    response = client.patch(f"/api/db/tickets_tickets?id=in.({ids})", data=json.dumps({"priority": "low"}),
                            content_type="application/json")
    assert response.status_code == 200
    assert Ticket.objects.get(pk=welt["fremd"].pk).priority == "normal"
    assert Ticket.objects.get(pk=welt["ticket"].pk).priority == "low"


# --- Zuteilen reihum und nach Organisation ------------------------------------------------


def _reihum(welt, *users):
    group = Group.objects.get(name="support")
    for user in users:
        user.groups.add(group)
    TicketRouting.objects.create(company=welt["erste"], queues=["support"], assign={"round_robin": ["support"]})


def _neu(welt, title, **extra):
    with acting_as(welt["anna"]):
        return Ticket.objects.create(**{"user": welt["anna"], "title": title, "organization": welt["acme"], "queue": "support",
                                        **extra})


def test_reihum_gleichmaessig_ohne_abwesende(welt):
    anna, bert = welt["anna"], welt["bert"]
    _reihum(welt, anna)
    order = [_neu(welt, f"T{i}").assigned_to_id for i in range(4)]
    assert sorted(order[:2]) == sorted([anna.pk, bert.pk]) and order[2:] == order[:2]
    TicketNotifySettings.objects.create(user=bert, away=True)
    assert {_neu(welt, f"A{i}").assigned_to_id for i in range(2)} == {anna.pk}


def test_reihum_nur_team_des_unternehmens_und_nie_kunden(welt):
    kunde, cora = welt["kunde"], welt["cora"]
    _reihum(welt, kunde, cora)  # in der Gruppe, aber Kunde bzw. anderes Unternehmen
    found = {_neu(welt, f"T{i}").assigned_to_id for i in range(3)}
    assert found == {welt["bert"].pk}


def test_reihum_aendert_nichts_gesetztes_und_nicht_beim_spiegeln(welt):
    _reihum(welt)
    assert _neu(welt, "Gesetzt", assigned_to=welt["anna"]).assigned_to_id == welt["anna"].pk
    with acting_as(welt["anna"]):
        gespiegelt = Ticket.objects.create(user=welt["anna"], title="Aus Deck", queue="support",
                                           external_source="nextcloud_deck", external_id="7", organization=welt["acme"])
    assert gespiegelt.assigned_to_id is None


def test_betreuer_der_organisation(welt):
    anna = welt["anna"]
    Organization.objects.filter(pk=welt["acme"].pk).update(assigned_to=anna)
    TicketRouting.objects.create(company=welt["erste"], assign={"organization_owner": True})
    assert _neu(welt, "Neu", queue="").assigned_to_id == anna.pk
    # Ein Betreuer, der nicht zum Team gehoert, wird es nicht.
    Organization.objects.filter(pk=welt["acme"].pk).update(assigned_to=welt["cora"])
    assert _neu(welt, "Neu2", queue="").assigned_to_id is None


def test_einstellung_reihum_nur_bekannte_warteschlangen(client, welt):
    login(client, welt["chefin"])
    body = {"company_id": str(welt["erste"].pk), "queues": ["support"], "assign": {"round_robin": ["fremd"]}}
    assert send(client, "put", "/api/tickets/routing", body).status_code == 400
    body["assign"] = {"round_robin": ["support"], "organization_owner": True}
    response = send(client, "put", "/api/tickets/routing", body)
    assert response.status_code == 200 and response.json()["assign"] == body["assign"]
    assert client.get(f"/api/tickets/routing/settings?company_id={welt['erste'].pk}").json()["assign"] == body["assign"]
    login(client, welt["anna"])
    assert client.get("/api/tickets/routing/settings").status_code == 403


def test_abwesend_nur_eigenes_konto(client, welt):
    login(client, welt["bert"])
    assert send(client, "put", "/api/tickets/notifications", {"away": True}).json()["away"] is True
    assert TicketNotifySettings.objects.get(user=welt["bert"]).away is True
    assert not TicketNotifySettings.objects.filter(user=welt["anna"]).exists()


# --- Eigene Textbausteine, Sprache ---------------------------------------------------------


def test_eigene_textbausteine(client, welt):
    ticket = welt["ticket"]
    TicketTemplates.objects.filter(pk=1).delete()
    TicketTemplates.objects.create(pk=1, items=[{"id": "a5d3c0de-0000-4000-8000-000000000001", "name": "Gruss",
                                                 "shortcut": "gruss", "body": "Hallo {vorname}", "body_en": ""}])
    login(client, welt["anna"])
    put = send(client, "put", "/api/tickets/templates/mine", {"items": [
        {"name": "Mein Gruss", "shortcut": "gruss", "body": "Moin {vorname}"}]})
    assert put.status_code == 200
    mine = put.json()["items"][0]
    found = client.get(f"/api/tickets/{ticket.pk}/templates").json()["items"]
    assert [i["personal"] for i in found] == [False, True]
    # Das Kuerzel des Unternehmens gilt - das eigene verdeckt es nicht.
    assert found[1]["shortcut"] == ""
    text = send(client, "post", f"/api/tickets/{ticket.pk}/templates/{mine['id']}/render").json()["text"]
    assert text == "Moin Eva"
    # Ein anderes Konto sieht sie nicht und kann sie nicht einsetzen.
    login(client, welt["bert"])
    assert client.get("/api/tickets/templates/mine").json()["items"] == []
    assert len(client.get(f"/api/tickets/{ticket.pk}/templates").json()["items"]) == 1
    assert send(client, "post", f"/api/tickets/{ticket.pk}/templates/{mine['id']}/render").status_code == 404
    # Kunden nicht.
    login(client, welt["kunde"])
    assert client.get("/api/tickets/templates/mine").status_code in (401, 403)


def test_textbaustein_in_der_sprache_des_kontakts(client, welt):
    from .language import ticket_language

    ticket = welt["ticket"]
    TicketTemplates.objects.filter(pk=1).delete()
    TicketTemplates.objects.create(pk=1, items=[{"id": "a5d3c0de-0000-4000-8000-000000000002", "name": "Gruss",
                                                 "shortcut": "", "body": "Hallo {vorname}", "body_en": "Hello {first_name}"}])
    login(client, welt["anna"])
    path = f"/api/tickets/{ticket.pk}/templates/a5d3c0de-0000-4000-8000-000000000002/render"
    assert send(client, "post", path).json() == {"text": "Hallo Eva", "language": ""}
    Contact.objects.filter(pk=welt["eva"].pk).update(language="en")
    assert send(client, "post", path).json() == {"text": "Hello Eva", "language": "en"}
    # Ohne Angabe am Kontakt: die Sprache des Portal-Zugangs derselben Organisation mit seiner Adresse.
    Contact.objects.filter(pk=welt["eva"].pk).update(language="")
    from core.backend.platform.models import PortalAccount

    PortalAccount.objects.filter(user=welt["kunde"]).update(subject=str(welt["acme"].pk))
    UserSettings.objects.update_or_create(user=welt["kunde"], defaults={"language": "en"})
    assert ticket_language(Ticket.objects.get(pk=ticket.pk)) == "en"
    # Ein Zugang einer anderen Organisation mit derselben Adresse zaehlt nicht.
    PortalAccount.objects.filter(user=welt["kunde"]).update(subject=str(welt["moto"].pk))
    assert ticket_language(Ticket.objects.get(pk=ticket.pk)) == ""


def test_sprache_am_kontakt_nur_bekannte(welt):
    eva = Contact.objects.get(pk=welt["eva"].pk)
    eva.language = "<script>"
    eva.save()
    assert Contact.objects.get(pk=eva.pk).language == ""


# --- Suche ueber alle Module ----------------------------------------------------------------


def test_suche_findet_nur_sichtbare(welt):
    from .search import search

    found = search(welt["anna"], "Drucker", 10)
    assert [hit["href"] for hit in found] == [f"/tickets/ticket/{welt['ticket'].pk}"]
    assert search(welt["anna"], "Bei OM", 10) == []
    assert search(welt["cora"], welt["ticket"].display_id, 10) == []
    assert search(welt["anna"], welt["ticket"].display_id, 10)[0]["kind"] == "tickets.search.ticket"
    # So, wie die Oberflaeche die Nummer zeigt (`O3305T1` -> `O3305-T1`), findet sie das Ticket auch.
    from core.backend.database.numbers import format_number

    kurz = format_number(welt["ticket"].display_id)
    assert "-" in kurz, kurz
    assert [hit["number"] for hit in search(welt["anna"], kurz, 10)] == [welt["ticket"].display_id]
    assert search(welt["cora"], kurz, 10) == []


# --- Endpunkte ohne Test bis 0.6 -------------------------------------------------------------


def test_einstellungen_der_kategorien_lesen(client, welt):
    login(client, welt["chefin"])
    found = client.get("/api/tickets/routing/settings").json()
    assert found["company_id"] is None and found["own"] is False and "assign" in found
    assert client.get(f"/api/tickets/routing/settings?company_id={welt['zweite'].pk}").json()["company_id"] == str(welt["zweite"].pk)


def test_formular_neues_token(client, welt):
    login(client, welt["chefin"])
    form = send(client, "post", "/api/tickets/webforms/forms", {"name": "Kontakt"}).json()
    fid = form["id"]
    rotated = send(client, "post", f"/api/tickets/webforms/forms/{fid}/token").json()
    assert rotated["webhook_url"] != form["webhook_url"]
    login(client, welt["anna"])
    assert send(client, "post", f"/api/tickets/webforms/forms/{fid}/token").status_code == 403
