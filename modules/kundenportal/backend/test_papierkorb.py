"""
Papierkorb (Core 1.3.8) im Kunden-Portal: ein Ticket im Papierkorb gibt es fuer den Kunden nicht, und
liegt seine Organisation dort, zeigt das Portal gar nichts mehr - bis sie zurueckkommt.
"""

from django.apps import apps

from .test_portal import kunde, welt  # noqa: F401 - dieselbe Welt: Acme mit Ticket „Drucker“, ein Kunde


def test_ein_ticket_im_papierkorb_sieht_der_kunde_nicht(kunde, welt):
    welt["eigenes"].delete()
    assert kunde.get("/api/portal/tickets").json()["tickets"] == []
    assert kunde.get(f"/api/portal/tickets/{welt['eigenes'].id}").status_code == 404


def test_liegt_die_organisation_im_papierkorb_zeigt_das_portal_nichts(kunde, welt):
    from core.backend.database.trash import restore

    welt["acme"].delete()
    assert kunde.get("/api/portal/tickets").status_code == 403
    assert kunde.get("/api/portal/me").status_code == 403
    assert kunde.get(f"/api/portal/tickets/{welt['eigenes'].id}").status_code == 403
    restore(apps.get_model("crm", "Organization"), [welt["acme"].pk])
    assert [t["title"] for t in kunde.get("/api/portal/tickets").json()["tickets"]] == ["Drucker"]
