"""
Support im Team (Ticket 0.6): Geschaeftszeiten in den Fristen, Textbausteine, Kategorien und
Warteschlangen, Benachrichtigungen - je Unternehmen getrennt, nie im Portal.
"""

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.platform.models import Company, CompanyMember, Notification, PortalAccount

from . import sla
from .api import add_comment
from .models import Ticket, TicketNotifySettings, TicketRouting, TicketSla, TicketTemplates

PASSWORD = "Richtig-2026-x"
BERLIN = ZoneInfo("Europe/Berlin")
Organization = apps.get_model("crm", "Organization")
Contact = apps.get_model("crm", "Contact")
HOURS = {"enabled": True, "days": [0, 1, 2, 3, 4], "start": "08:00", "end": "17:00", "timezone": "Europe/Berlin",
         "holidays": ["2026-12-25", "2026-12-24"]}


def send(client, method, path, body=None):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


@pytest.fixture(autouse=True)
def ohne_projekte(settings, tmp_path):
    from core.backend.registry.state import ModuleState, write_state

    settings.DATA_DIR = tmp_path
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))


@pytest.fixture
def welt(db):
    """Zwei Unternehmen; anna und chefin im ersten, cora in OpenMoto. Ein Kunde im Portal."""
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD, first_name=n.title()) for n in ("anna", "bert", "cora"))
    chefin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, is_superuser=True)
    for user, company in ((anna, erste), (bert, erste), (cora, zweite), (chefin, erste), (chefin, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    support = Group.objects.create(name="support")
    bert.groups.add(support)
    kunde = User.objects.create_user("kunde", password=PASSWORD, email="eva@acme.de")
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject="x", company=erste)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        eva = Contact.objects.create(user=anna, organization=acme, first_name="Eva", last_name="Berg", email="eva@acme.de")
        ticket = Ticket.objects.create(user=anna, title="Drucker", organization=acme, contact=eva)
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
        fremd = Ticket.objects.create(user=cora, title="Bei OM", organization=moto)
    return {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "chefin": chefin,
            "kunde": kunde, "acme": acme, "eva": eva, "ticket": ticket, "fremd": fremd, "moto": moto}


# --- Geschaeftszeiten ---------------------------------------------------------------------


def at(*args):
    return datetime(*args, tzinfo=BERLIN)


def test_frist_ueber_das_wochenende():
    # Freitag 16:30 + 1 Stunde Arbeitszeit = Montag 08:30.
    assert sla.add_business_minutes(at(2026, 10, 30, 16, 30), 60, HOURS) == at(2026, 11, 2, 8, 30)
    # Samstag angelegt: die Uhr laeuft ab Montag 08:00.
    assert sla.add_business_minutes(at(2026, 10, 31, 11, 0), 120, HOURS) == at(2026, 11, 2, 10, 0)
    # Vor Beginn angelegt, mehrere Tage: 2 Arbeitstage = 18 h.
    assert sla.add_business_minutes(at(2026, 11, 2, 6, 0), 18 * 60, HOURS) == at(2026, 11, 3, 17, 0)


def test_frist_ueber_feiertage_und_zeitumstellung():
    # Mittwoch 23.12. 16:00 + 2 h: 24. und 25. sind Feiertage, 26./27. Wochenende -> Montag 28.12. 09:00.
    assert sla.add_business_minutes(at(2026, 12, 23, 16, 0), 120, HOURS) == at(2026, 12, 28, 9, 0)
    # Ueber die Umstellung auf Winterzeit (25.10.2026): Freitag 16:00 + 2 h = Montag 09:00 Ortszeit.
    result = sla.add_business_minutes(at(2026, 10, 23, 16, 0), 120, HOURS)
    assert result.astimezone(BERLIN).replace(tzinfo=None) == datetime(2026, 10, 26, 9, 0)
    # Ohne Geschaeftszeiten durchgehend, ohne Arbeitstage keine erreichbare Frist.
    assert sla.add_business_minutes(at(2026, 10, 30, 16, 30), 60, {}) == at(2026, 10, 30, 17, 30)
    assert sla.add_business_minutes(at(2026, 10, 30, 16, 30), 60, {**HOURS, "days": []}) is None


def test_geschaeftszeiten_werden_geprueft():
    assert sla.clean_hours(HOURS)["holidays"] == ["2026-12-24", "2026-12-25"]
    for bad in ({**HOURS, "start": "18:00"}, {**HOURS, "days": [7]}, {**HOURS, "days": [True]},
                {**HOURS, "timezone": "Mars/Base"}, {**HOURS, "holidays": ["2026-02-30"]}, {**HOURS, "holidays": ["morgen"]}):
        with pytest.raises(ValueError):
            sla.clean_hours(bad)


def test_faellig_steht_am_ticket_und_folgt_den_einstellungen(client, welt):
    login(client, welt["chefin"])
    body = {"enabled": True, "targets": {"normal": {"response": 60}}, "hours": HOURS, "company_id": str(welt["erste"].pk)}
    response = send(client, "put", "/api/tickets/sla", body)
    assert response.status_code == 200 and response.json()["hours"]["enabled"] is True
    ticket = Ticket.objects.get(pk=welt["ticket"].pk)
    assert ticket.response_due_at == sla.add_business_minutes(ticket.created_at, 60, sla.clean_hours(HOURS))
    # Das fremde Unternehmen hat keine Fristen - sein Ticket bleibt ohne.
    assert Ticket.objects.get(pk=welt["fremd"].pk).response_due_at is None
    assert send(client, "put", "/api/tickets/sla", {**body, "hours": {**HOURS, "end": "07:00"}}).status_code == 400
    # Ohne Recht keine Geschaeftszeiten.
    login(client, welt["anna"])
    assert send(client, "put", "/api/tickets/sla", body).status_code == 403


def test_bald_faellig_meldet_einmal_dem_zustaendigen(welt, django_capture_on_commit_callbacks):
    TicketSla.objects.update_or_create(pk=1, defaults={"enabled": True, "targets": {"normal": {"response": 60}}})
    ticket = welt["ticket"]
    Ticket.objects.filter(pk=ticket.pk).update(assigned_to=welt["bert"])
    Ticket.objects.filter(pk=ticket.pk).update(created_at=ticket.created_at - timedelta(minutes=50))
    sla.check()
    sla.check()
    rows = Notification.objects.filter(user=welt["bert"], key="tickets.notify.due.response")
    assert rows.count() == 1 and rows.get().href == f"/tickets/ticket/{ticket.pk}"


# --- Textbausteine -------------------------------------------------------------------------


def test_textbaustein_mit_platzhaltern(client, welt):
    login(client, welt["chefin"])
    items = [{"name": "Begrüßung", "shortcut": "hallo",
              "body": "Hallo {vorname} {nachname},\nzu {nummer} ({organisation}) melde ich mich. {unbekannt} {bearbeiter}"},
             {"name": "Kein Doppel", "shortcut": "", "body": "{titel}"}]
    saved = send(client, "put", "/api/tickets/templates", {"items": items})
    assert saved.status_code == 200
    first, second = saved.json()["items"]
    ticket = welt["ticket"]
    # Ein Titel mit Platzhalter wird nicht noch einmal ersetzt.
    Ticket.objects.filter(pk=ticket.pk).update(title="Drucker {vorname}")
    login(client, welt["anna"])
    listed = client.get(f"/api/tickets/{ticket.pk}/templates").json()["items"]
    assert [i["shortcut"] for i in listed] == ["hallo", ""]
    text = send(client, "post", f"/api/tickets/{ticket.pk}/templates/{first['id']}/render").json()["text"]
    assert text == f"Hallo Eva Berg,\nzu {ticket.display_id} (Acme) melde ich mich. {{unbekannt}} Anna"
    again = send(client, "post", f"/api/tickets/{ticket.pk}/templates/{second['id']}/render").json()["text"]
    assert again == "Drucker {vorname}"
    assert send(client, "post", f"/api/tickets/{ticket.pk}/templates/unbekannt/render").status_code == 404


def test_textbausteine_nur_vom_admin_und_geprueft(client, welt):
    login(client, welt["anna"])
    assert send(client, "put", "/api/tickets/templates", {"items": []}).status_code == 403
    assert client.get("/api/tickets/templates/settings").status_code == 403
    login(client, welt["chefin"])
    for bad in ([{"name": "", "body": "x"}], [{"name": "a", "body": "x", "shortcut": "A B"}],
                [{"name": "a", "body": "x", "shortcut": "k"}, {"name": "b", "body": "y", "shortcut": "k"}],
                [{"name": "a", "body": "x" * 5001}], "kein"):
        assert send(client, "put", "/api/tickets/templates", {"items": bad}).status_code == 400


def test_textbausteine_je_unternehmen(client, welt):
    login(client, welt["chefin"])
    send(client, "put", "/api/tickets/templates", {"items": [{"name": "Für alle", "body": "A"}]})
    own = send(client, "put", "/api/tickets/templates", {"items": [{"name": "Nur OM", "body": "B {organisation}"}],
                                                          "company_id": str(welt["zweite"].pk)})
    assert own.json()["own"] is True
    login(client, welt["cora"])
    items = client.get(f"/api/tickets/{welt['fremd'].pk}/templates").json()["items"]
    assert [i["name"] for i in items] == ["Nur OM"]
    # Ein Ticket eines anderen Unternehmens gibt es nicht - auch nicht seine Bausteine.
    assert client.get(f"/api/tickets/{welt['ticket'].pk}/templates").status_code == 404
    assert send(client, "post", f"/api/tickets/{welt['ticket'].pk}/templates/{items[0]['id']}/render").status_code == 404


def test_portal_sieht_keine_internen_felder(client, welt):
    from modules.tickets.public import customer_ticket, customer_tickets

    TicketRouting.objects.update_or_create(pk=1, defaults={"categories": [{"key": "druck", "label": "Drucker"}],
                                                           "queues": ["support"]})
    TicketTemplates.objects.update_or_create(pk=1, defaults={"items": [{"id": "1", "name": "Geheim-Name", "shortcut": "g", "body": "x"}]})
    ticket = Ticket.objects.get(pk=welt["ticket"].pk)
    ticket.category, ticket.queue = "druck", "support"
    ticket.save()
    add_comment(ticket, welt["anna"], "Interne Notiz")
    found = customer_ticket(welt["acme"].pk, ticket.pk)
    text = json.dumps(found) + json.dumps(customer_tickets(welt["acme"].pk))
    for secret in ("druck", "support", "Geheim-Name", "Interne Notiz", "queue", "category"):
        assert secret not in text
    # Ein Portal-Konto erreicht die Endpunkte des Teams nicht.
    login(client, welt["kunde"])
    for path in (f"/api/tickets/{ticket.pk}/templates", "/api/tickets/routing", "/api/tickets/notifications"):
        assert client.get(path).status_code in (401, 403, 404)


# --- Kategorien und Warteschlangen ------------------------------------------------------------


def test_regel_weist_neue_tickets_zu(client, welt):
    login(client, welt["chefin"])
    body = {"categories": [{"key": "druck", "label": "Drucker"}, {"key": "rechnung", "label": "Rechnung"}],
            "queues": ["support"], "rules": [{"category": "druck", "queue": "support", "assign_to": welt["bert"].pk}]}
    assert send(client, "put", "/api/tickets/routing", body).status_code == 200
    with acting_as(welt["anna"]):
        neu = Ticket.objects.create(user=welt["anna"], title="Papierstau", organization=welt["acme"], category="druck")
        anders = Ticket.objects.create(user=welt["anna"], title="Frage", organization=welt["acme"], category="rechnung")
    assert (neu.queue, neu.assigned_to_id) == ("support", welt["bert"].pk)
    assert (anders.queue, anders.assigned_to_id) == ("", None)
    # Kategorie spaeter gesetzt: die Regel greift, setzt aber nichts, was schon gesetzt ist.
    anders.assigned_to = welt["anna"]
    anders.category = "druck"
    anders.save()
    assert (anders.queue, anders.assigned_to_id) == ("support", welt["anna"].pk)
    # Das Team liest Kategorien und Warteschlangen.
    login(client, welt["anna"])
    assert client.get("/api/tickets/routing").json()["queues"] == ["support"]


def test_nur_bekannte_kategorien_und_das_team(client, welt):
    TicketRouting.objects.update_or_create(pk=1, defaults={"categories": [{"key": "druck", "label": "Drucker"}],
                                                           "queues": ["support"]})
    ticket = Ticket.objects.get(pk=welt["ticket"].pk)
    for field, value in (("category", "gibtsnicht"), ("queue", "fremde-gruppe")):
        setattr(ticket, field, value)
        with pytest.raises(DataRuleError):
            ticket.save()
        ticket.refresh_from_db()
    # Zustaendig nur aus dem Team des Unternehmens: nicht cora (anderes Unternehmen), nie ein Kunde.
    for user in (welt["cora"], welt["kunde"]):
        ticket.assigned_to = user
        with pytest.raises(DataRuleError):
            ticket.save()
        ticket.refresh_from_db()
    login(client, welt["anna"])
    patch = send(client, "patch", f"/api/db/tickets_tickets?id=eq.{ticket.pk}", {"assigned_to_id": welt["kunde"].pk})
    assert patch.status_code == 400
    login(client, welt["chefin"])
    rule = {"categories": [{"key": "druck", "label": "Drucker"}], "queues": ["support"],
            "rules": [{"category": "druck", "queue": "support", "assign_to": welt["kunde"].pk}]}
    assert send(client, "put", "/api/tickets/routing", rule).status_code == 400
    assert send(client, "put", "/api/tickets/routing", {**rule, "rules": [], "queues": ["gibtsnicht"]}).status_code == 400
    assert send(client, "put", "/api/tickets/routing", {"categories": [{"key": "A B", "label": "x"}]}).status_code == 400


# --- Benachrichtigungen ------------------------------------------------------------------------


def test_zuteilung_meldet_dem_neuen_zustaendigen(client, welt):
    ticket = Ticket.objects.get(pk=welt["ticket"].pk)
    with acting_as(welt["anna"]):
        ticket.assigned_to = welt["bert"]
        ticket.save()
    row = Notification.objects.get(user=welt["bert"])
    assert row.key == "tickets.notify.assigned" and row.params["number"] == ticket.display_id
    # Wer sich selbst nimmt, bekommt keine Meldung.
    with acting_as(welt["anna"]):
        ticket.assigned_to = welt["anna"]
        ticket.save()
    assert not Notification.objects.filter(user=welt["anna"]).exists()


def test_antwort_des_kunden_und_abschalten(client, welt):
    from modules.tickets.public import add_customer_reply

    ticket = Ticket.objects.get(pk=welt["ticket"].pk)
    Ticket.objects.filter(pk=ticket.pk).update(assigned_to=welt["bert"])
    add_customer_reply(welt["acme"].pk, ticket.pk, welt["kunde"], "Geht wieder nicht.")
    assert Notification.objects.filter(user=welt["bert"], key="tickets.notify.reply").count() == 1
    # bert schaltet die Antworten ab - ueber seinen eigenen Endpunkt.
    login(client, welt["bert"])
    assert client.get("/api/tickets/notifications").json() == {"assigned": True, "reply": True, "due": True, "away": False}
    assert send(client, "put", "/api/tickets/notifications", {"reply": False}).json()["reply"] is False
    add_customer_reply(welt["acme"].pk, ticket.pk, welt["kunde"], "Noch einmal.")
    assert Notification.objects.filter(user=welt["bert"], key="tickets.notify.reply").count() == 1
    assert TicketNotifySettings.objects.get(user=welt["bert"]).assigned is True
    # Ohne Zustaendigen: die Gruppe der Warteschlange.
    TicketRouting.objects.update_or_create(pk=1, defaults={"queues": ["support"]})
    TicketNotifySettings.objects.filter(user=welt["bert"]).update(reply=True)
    Ticket.objects.filter(pk=ticket.pk).update(assigned_to=None, queue="support")
    add_customer_reply(welt["acme"].pk, ticket.pk, welt["kunde"], "Hallo?")
    assert Notification.objects.filter(user=welt["bert"], key="tickets.notify.reply").count() == 2
