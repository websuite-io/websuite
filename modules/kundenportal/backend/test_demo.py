"""`kundenportal_demo`: Organisation, Zugang, drei Anliegen - zweimal laufen legt nichts doppelt an."""

import io
import json

from django.contrib.auth import get_user_model
from django.core.management import call_command


def test_demo_zweimal(db, client):
    get_user_model().objects.create_user("team", password="Richtig-2026-x", is_staff=True)
    call_command("kundenportal_demo", user="team", stdout=io.StringIO())
    call_command("kundenportal_demo", user="team", stdout=io.StringIO())

    assert client.login(username="kunde-demo", password="Portal-Demo-2026")
    data = client.get("/api/portal/tickets").json()
    tickets = data["tickets"] if isinstance(data, dict) else data
    # Drei aus `tickets_demo`, eines von `it-demo` in seinem Projekt (0.5).
    assert len(tickets) == 4
    assert {t["status"] for t in tickets} == {"in_progress", "waiting", "done", "open"}
    # Die interne Notiz des Teams sieht der Kunde nicht, die Antworten schon.
    seen = json.dumps([client.get(f"/api/portal/tickets/{t['id']}").json() for t in tickets], ensure_ascii=False)
    assert "Fernwartung 10:30" not in seen
    assert "Dienstag 14 Uhr ist eingetragen" in seen

    # Projekte: das freigegebene sieht der Kunde, das interne nicht.
    projects = client.get("/api/portal/projects").json()
    names = [p["name"] for p in (projects["projects"] if isinstance(projects, dict) else projects)]
    assert names == ["Neues Kassensystem in allen Filialen"]

    # Rechnungen: die drei gebuchten, nicht der Entwurf.
    invoices = client.get("/api/portal/invoices").json()["invoices"]
    assert sorted(i["status"] for i in invoices) == ["Overdue", "Paid", "Unpaid"]
    assert client.get("/api/portal/me").json()["access"]["admin"] is True

    # Der zweite Zugang (0.5): nur ein Projekt - und nur dessen Anliegen.
    client.logout()
    assert client.login(username="it-demo", password="Portal-Demo-2026")
    access = client.get("/api/portal/me").json()["access"]
    assert access["admin"] is False and access["invoices"] == "projects" and len(access["projects"]) == 1
    assert [t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]] == ["Kassendrucker druckt keine Belege"]


def test_im_echtbetrieb_keine_demo(db, settings):
    """Sicherheits-Review 25.10.2026: kein Zugang mit oeffentlich bekanntem Passwort auf einem echten Server."""
    import pytest as _pytest
    from django.core.management import CommandError, call_command

    from django.contrib.auth import get_user_model

    get_user_model().objects.create_user("team", password="geheim-123-x", is_staff=True)
    settings.PRODUCTION = True
    with _pytest.raises(CommandError, match="Echtbetrieb"):
        call_command("kundenportal_demo", user="team")
    assert not get_user_model().objects.filter(username="kunde-demo").exists()
