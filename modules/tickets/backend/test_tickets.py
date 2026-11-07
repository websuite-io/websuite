"""Tickets: gemeinsame Sicht, Nummern, Verlauf, Kommentare, Sicherung, MCP."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.registry import MCP_TOOLS, McpToolError

from .models import Ticket, TicketEvent


@pytest.fixture(autouse=True)
def ohne_projekte(settings):
    """
    Die Tickets fuer sich, wie ohne die Erweiterung `projekte.tickets`: die Nummer haengt an der
    Organisation (`O1T1`). Mit ihr kommt jedes Ticket an ein Projekt - das pruefen die Tests der
    Erweiterung (`modules/projekte/extensions/tickets/`).
    """
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user("ben", password="geheim123")


@pytest.fixture
def firma(konten):
    # Aus dem CRM nur über die App-Registry - importiert wird aus einem anderen Modul nichts.
    return apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Acme")


def anmelden(client, name):
    assert client.login(username=name, password="geheim123")


def post(client, url, row):
    return client.post(url, data=json.dumps(row), content_type="application/json")


def test_anlegen_ueber_api_db_mit_nummer_und_verlauf(client, konten, firma):
    anmelden(client, "anna")
    response = post(client, "/api/db/tickets_tickets", {"title": "Drucker", "organization_id": str(firma.id)})
    assert response.status_code == 200, response.content
    row = response.json()[0]
    assert row["display_id"] == "O1T1"
    assert row["organization_name"] == "Acme"
    assert row["status"] == "open"
    zweite = post(client, "/api/db/tickets_tickets", {"title": "Mail"}).json()[0]
    assert zweite["display_id"] == "T1"  # ohne Organisation: eigene Zählung
    assert TicketEvent.objects.filter(ticket_id=row["id"], kind="created").count() == 1


def test_alle_sehen_alle_tickets(client, konten):
    anna, _ = konten
    Ticket.objects.create(user=anna, title="Von Anna")
    anmelden(client, "ben")
    rows = client.get("/api/db/tickets_tickets").json()
    assert [r["title"] for r in rows] == ["Von Anna"]


def test_statuswechsel_steht_im_verlauf_und_erledigt_setzt_die_zeit(client, konten):
    anna, ben = konten
    ticket = Ticket.objects.create(user=anna, title="Drucker")
    anmelden(client, "ben")
    response = client.patch(
        f"/api/db/tickets_tickets?id=eq.{ticket.id}",
        data=json.dumps({"status": "done", "assigned_to_id": ben.pk}), content_type="application/json",
    )
    assert response.status_code == 200, response.content
    ticket.refresh_from_db()
    assert ticket.closed_at is not None
    wechsel = TicketEvent.objects.get(ticket=ticket, kind="status_change")
    assert (wechsel.status_from, wechsel.status_to, wechsel.user) == ("open", "done", ben)
    assert TicketEvent.objects.get(ticket=ticket, kind="change").changes == {"assigned_to_id": ["", str(ben.pk)]}
    ticket.status = "open"
    ticket.save()
    assert Ticket.objects.get(pk=ticket.pk).closed_at is None


def test_der_verlauf_ist_nur_lesbar(client, konten):
    ticket = Ticket.objects.create(user=konten[0], title="Drucker")
    anmelden(client, "anna")
    assert client.get(f"/api/db/tickets_events?ticket_id=eq.{ticket.id}").status_code == 200
    antwort = post(client, "/api/db/tickets_events", {"ticket_id": str(ticket.id), "kind": "comment", "body": "x"})
    assert antwort.status_code == 405
    assert client.delete(f"/api/db/tickets_events?ticket_id=eq.{ticket.id}").status_code == 405


def test_kommentar_ueber_die_eigene_adresse(client, konten):
    ticket = Ticket.objects.create(user=konten[0], title="Drucker")
    anmelden(client, "ben")
    response = post(client, f"/api/tickets/{ticket.id}/comments", {"body": "  Toner bestellt  "})
    assert response.status_code == 200, response.content
    assert response.json()["body"] == "Toner bestellt"
    assert TicketEvent.objects.get(ticket=ticket, kind="comment").user == konten[1]
    assert post(client, f"/api/tickets/{ticket.id}/comments", {"body": " "}).status_code == 400


def test_kommentar_ohne_anmeldung_geht_nicht(client, konten):
    ticket = Ticket.objects.create(user=konten[0], title="Drucker")
    assert post(client, f"/api/tickets/{ticket.id}/comments", {"body": "x"}).status_code == 401


def test_eine_geloeschte_organisation_nimmt_ihre_tickets_nicht_mit(konten, firma):
    ticket = Ticket.objects.create(user=konten[0], title="Drucker", organization=firma)
    # Im Papierkorb (Core 1.3.8) behaelt das Ticket den Verweis - die Organisation kann zurueckkommen.
    firma.delete()
    ticket.refresh_from_db()
    assert ticket.organization_id == firma.pk
    # Endgueltig geloescht: das Ticket bleibt, ohne Organisation (wie vorher).
    firma.hard_delete()
    ticket.refresh_from_db()
    assert ticket.organization_id is None


def test_sicherung_rundlauf(konten, firma):
    anna, _ = konten
    with acting_as(anna):
        ticket = Ticket.objects.create(user=anna, title="Drucker", organization=firma)
        ticket.status = "in_progress"
        ticket.save()
    # Nur die Tabellen der Tickets - andere Module tragen eigene (nur lesbare) Zeilen bei, etwa Vorlagen.
    data = {name: [row_to_dict(r, table) for r in qs] for name, table, qs in export_tables(anna)
            if name.startswith("tickets_")}
    assert len(data["tickets_tickets"]) == 1
    assert len(data["tickets_events"]) == 2
    TicketEvent.objects.all().delete()
    Ticket.objects.all().delete()
    data = {"format": "modulstack-backup", **data}
    # Ohne Adminrecht kommt das Ticket zurueck, die Chronik nicht - sie ist in `/api/db` nur lesbar.
    written = restore_atomically(anna, data, lambda path: None)
    assert written["Nur lesbar, nicht eingespielt"] == 2 and not TicketEvent.objects.exists()
    Ticket.objects.all().delete()
    chefin = get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    restore_atomically(chefin, data, lambda path: None)
    wieder = Ticket.objects.get()
    assert (wieder.display_id, wieder.status, wieder.organization_id) == ("O1T1", "in_progress", firma.id)
    assert sorted(TicketEvent.objects.values_list("kind", flat=True)) == ["created", "status_change"]
    # Ein zweites Einlesen legt nichts doppelt an.
    restore_atomically(chefin, data, lambda path: None)
    assert Ticket.objects.count() == 1


def test_mcp_werkzeuge(konten, firma):
    anna, ben = konten
    run = lambda name, args: MCP_TOOLS[name].handler(anna, args)  # noqa: E731
    with acting_as(anna):
        neu = run("tickets_create", {"title": "VPN", "organization_id": str(firma.id), "assigned_to": "ben"})
        assert neu["number"] == "O1T1" and neu["assigned_to"] == "ben"
        run("tickets_comment", {"ticket_id": "T1", "body": "Zugang geprüft"})
        run("tickets_update", {"ticket_id": "T1", "status": "done"})
        assert run("tickets_list", {})["tickets"] == []
        assert len(run("tickets_list", {"include_done": True})["tickets"]) == 1
        verlauf = run("tickets_get", {"ticket_id": neu["id"]})["history"]
    assert [e["kind"] for e in verlauf] == ["created", "comment", "status_change"]
    with pytest.raises(McpToolError):
        run("tickets_update", {"ticket_id": "T9"})
    with pytest.raises(McpToolError):
        run("tickets_create", {"title": "x", "priority": "dringend"})


def test_nummer_nach_dem_id_schema(konten, firma):
    """`T{n}` hinter der Organisation, gezählt je Organisation; ohne Organisation nur `T{n}`. Bleibt."""
    zweite = apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Beta")
    a = Ticket.objects.create(user=konten[0], title="a", organization=firma)
    b = Ticket.objects.create(user=konten[0], title="b", organization=firma)
    c = Ticket.objects.create(user=konten[0], title="c", organization=zweite)
    d = Ticket.objects.create(user=konten[0], title="d")
    assert [t.display_id for t in (a, b, c, d)] == [
        f"{firma.display_id}T1", f"{firma.display_id}T2", f"{zweite.display_id}T1", "T1"]
    # Eine andere Organisation ändert die Nummer nicht - sie ist stabil.
    a.organization = zweite
    a.save()
    a.refresh_from_db()
    assert a.display_id == f"{firma.display_id}T1"


def test_mcp_findet_die_ganze_nummer(konten, firma):
    from .mcp_tools import find

    ticket = Ticket.objects.create(user=konten[0], title="a", organization=firma)
    assert find(konten[0], ticket.display_id.lower()).pk == ticket.pk



def test_sicherung_kapert_keine_fremde_nummer(konten, firma):
    """Sicherheits-Review 25.10.2026: eine praeparierte Sicherung belegt keine Nummer einer anderen
    Organisation, keine andere Schreibweise und keine Steuerzeichen."""
    import uuid

    from .mcp_tools import find

    zweite = apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Beta")
    chefin = get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    echt = Ticket.objects.create(user=konten[0], title="echt", organization=zweite)  # {zweite}T1
    fremd = f"{zweite.display_id}T5"
    rows = [
        {"id": str(uuid.uuid4()), "title": "a", "organization_id": str(firma.id), "number": 5,
         "parent": zweite.display_id, "display_id": fremd},
        {"id": str(uuid.uuid4()), "title": "b", "organization_id": str(firma.id), "number": 1,
         "parent": zweite.display_id.lower(), "display_id": f"{zweite.display_id.lower()}T1"},
        {"id": str(uuid.uuid4()), "title": "c", "organization_id": str(firma.id), "number": 2,
         "parent": f"{firma.display_id}\nBcc: x@y", "display_id": f"{firma.display_id}\nBcc: x@yT2"},
    ]
    restore_atomically(chefin, {"format": "modulstack-backup", "tickets_tickets": rows}, lambda path: None)
    eingespielt = Ticket.objects.filter(organization=firma)
    assert all(t.parent == firma.display_id and t.display_id.startswith(f"{firma.display_id}T") for t in eingespielt), \
        [t.display_id for t in eingespielt]
    assert find(konten[0], echt.display_id.lower()).pk == echt.pk


def test_der_titel_ist_einzeilig(konten, firma):
    """Sicherheits-Review 25.10.2026: ein Umbruch im Titel liess jede Mail an den Kunden scheitern
    (Django lehnt ihn im Betreff ab) - gespeichert wird er darum einzeilig, auf jedem Weg."""
    ticket = Ticket.objects.create(user=konten[0], title="Login\ngeht\r\nnicht\x85mehr", organization=firma)
    ticket.refresh_from_db()
    assert ticket.title == "Login geht nicht mehr"


def test_steuerzeichen_im_titel_werden_leerzeichen(konten, firma):
    """Auch Steuerzeichen, die kein Leerraum sind (NUL, ESC, BEL), und Zeilentrenner werden Leerzeichen."""
    from modules.tickets.public import create_customer_ticket

    ticket = Ticket.objects.create(user=konten[0], title="A\x00B\x1b[31mC\x07D\u2028E\u2029F\x7fG", organization=firma)
    ticket.refresh_from_db()
    assert ticket.title == "A B [31mC D E F G"
    out = create_customer_ticket(firma.id, konten[0], "Drucker\r\nBcc: x@y\x00", "")
    assert Ticket.objects.get(pk=out["id"]).title == "Drucker Bcc: x@y"
