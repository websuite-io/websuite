"""
Projekte mit Kurzzeichen (Core 1.3.5, Stufe 6): ein Unternehmen mit „Kurzzeichen vor die Nummer“
zaehlt seine Projekte in einem eigenen Kreis (`OM-…PR1`), Tickets darunter tragen es mit; das erste
Unternehmen zaehlt weiter im gemeinsamen Kreis - die Nummern verraten einander nichts.
"""

from core.backend.database.actor import acting_as

from .test_unternehmen import Project, Ticket, kartei, login, send, welt  # noqa: F401 - Fixtures

__all__ = ["welt"]


def test_eigener_kreis_mit_kurzzeichen(client, welt):
    zweite, acme = welt["zweite"], welt["acme"]
    zweite.number_prefix = True
    zweite.save()
    vorher = welt["web"].number
    with acting_as(welt["cora"]):
        om1 = Project.objects.create(name="OM eins", organization=acme, company=zweite)
        om2 = Project.objects.create(name="OM zwei", company=zweite)
    with acting_as(welt["anna"]):
        a = Project.objects.create(name="A", organization=acme)
    assert om1.display_id == f"OM-{acme.display_id}PR1"
    assert om2.display_id == "OM-PR2"
    # Das erste Unternehmen zaehlt hinter seinem letzten weiter - die zwei von OpenMoto zaehlen nicht mit.
    assert a.display_id == f"{acme.display_id}PR{vorher + 1}"
    # Ein Ticket am Projekt traegt das Kurzzeichen mit.
    login(client, welt["cora"])
    ticket = send(client, "post", "/api/db/tickets_tickets",
                  {"title": "T", "organization_id": str(acme.pk), "project_id": str(om1.pk)}).json()[0]
    assert ticket["display_id"] == f"OM-{acme.display_id}PR1T1"
    # Ohne Projekt: „Support“ von OpenMoto bekommt ebenso eine Nummer im eigenen Kreis.
    support = send(client, "post", "/api/db/tickets_tickets", {"title": "S", "organization_id": str(acme.pk)}).json()[0]
    assert support["display_id"] == f"OM-{acme.display_id}PR3T1"
    assert Ticket.objects.filter(display_id__startswith="OM-").count() == 2


def test_aus_bleibt_alles_wie_vorher(welt):
    with acting_as(welt["cora"]):
        om = Project.objects.create(name="OM", organization=welt["acme"], company=welt["zweite"])
    assert om.display_id == f"{welt['acme'].display_id}PR{welt['web'].number + 1}"
