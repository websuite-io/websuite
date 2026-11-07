"""Projekte im Portal: nur freigegebene Projekte der eigenen Organisation, Projekt am neuen Anliegen."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as

PASSWORD = "ein-langes-Passwort-17"


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db):
    """Zwei Firmen, je ein Ticket; das der Acme mit interner Notiz und Antwort."""
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara")
    team = User.objects.create_user("ben", password=PASSWORD, first_name="Ben")
    Organization = apps.get_model("crm", "Organization")
    Ticket = apps.get_model("tickets", "Ticket")
    acme = Organization.objects.create(user=admin, name="Acme")
    fremd = Organization.objects.create(user=admin, name="Fremd GmbH")
    with acting_as(team):
        eigenes = Ticket.objects.create(user=team, title="Drucker", organization=acme)
        fremdes = Ticket.objects.create(user=team, title="Geheim", organization=fremd)
    # Über das Modell, nicht über das Innere der Tickets - die Schichtregel gilt auch für Tests.
    Event = apps.get_model("tickets", "TicketEvent")
    Event.objects.create(ticket=eigenes, user=team, kind="comment", body="Kunde ist schwierig")
    Event.objects.create(ticket=eigenes, user=team, kind="comment", body="Toner ist bestellt", public=True)
    with acting_as(team):
        eigenes.assigned_to = team
        eigenes.save()
    return {"admin": admin, "team": team, "acme": acme, "fremd": fremd, "eigenes": eigenes, "fremdes": fremdes}


@pytest.fixture
def kunde(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    response = post(client, "/api/kundenportal/accounts",
                    {"organization_id": str(welt["acme"].id), "username": "kunde", "email": "k@acme.de", "first_name": "Kai"})
    assert response.status_code == 200, response.content
    # Seit 25.10.2026 ohne Passwort: der Kunde meldet sich über seinen Anmeldelink an.
    secret = response.json()["link"].split("#", 1)[1]
    client.logout()
    assert post(client, "/api/auth/link", {"secret": secret}).status_code == 200
    return client


def test_der_kunde_sieht_nur_freigegebene_projekte_seiner_organisation(kunde, welt):
    Project = apps.get_model("projekte", "Project")
    Task = apps.get_model("projekte", "Task")
    Milestone = apps.get_model("projekte", "Milestone")
    sichtbar = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"], portal_visible=True,
                                      status="active", owner=welt["team"])
    Milestone.objects.create(project=sichtbar, title="Entwurf", done=True)
    Task.objects.create(user=welt["team"], project=sichtbar, title="Interne Abstimmung", done=True)
    Task.objects.create(user=welt["team"], project=sichtbar, title="Texte")
    intern = Project.objects.create(user=welt["team"], name="Intern", organization=welt["acme"])
    fremd = Project.objects.create(user=welt["team"], name="Fremd", organization=welt["fremd"], portal_visible=True)

    liste = kunde.get("/api/portal/projects").json()["projects"]
    assert [p["name"] for p in liste] == ["Website"]
    assert (liste[0]["tasks_done"], liste[0]["tasks_total"]) == (1, 2)
    eins = kunde.get(f"/api/portal/projects/{sichtbar.id}").json()
    assert [{k: v for k, v in m.items() if k != "id"} for m in eins["milestones"]] == [
        {"title": "Entwurf", "done": True, "due_date": None}]
    assert eins["tasks"] == []  # keine Aufgabe freigegeben
    text = json.dumps(eins)
    assert "Interne Abstimmung" not in text and "owner" not in text and "ben" not in text
    assert kunde.get(f"/api/portal/projects/{intern.id}").status_code == 404
    assert kunde.get(f"/api/portal/projects/{fremd.id}").status_code == 404
    assert kunde.get("/api/db/projekte_projects").status_code in (403, 404)


def test_neues_anliegen_mit_projekt(kunde, welt):
    Project = apps.get_model("projekte", "Project")
    sichtbar = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"], portal_visible=True)
    intern = Project.objects.create(user=welt["team"], name="Intern", organization=welt["acme"])
    neu = post(kunde, "/api/portal/tickets", {"title": "Logo tauschen", "project_id": str(sichtbar.id)}).json()
    projekt = kunde.get(f"/api/portal/projects/{sichtbar.id}").json()
    assert [t["title"] for t in projekt["tickets"]] == ["Logo tauschen"] and neu["id"] == projekt["tickets"][0]["id"]
    # Das Projekt steht vorn in der Nummer (ID-Schema): O…PR1T1, gezählt je Projekt.
    assert neu["number"] == f"{sichtbar.display_id}T1", neu["number"]
    # Ohne Wahl ins Projekt „Support“ der Organisation (Nummern Stufe 3, `projekte.tickets`).
    ohne = post(kunde, "/api/portal/tickets", {"title": "Ohne Projekt"}).json()
    support = Project.objects.get(organization=welt["acme"], support=True)
    assert ohne["number"].startswith(f"{support.display_id}T"), ohne["number"]
    antwort = post(kunde, "/api/portal/tickets", {"title": "Ins interne Projekt", "project_id": str(intern.id)})
    assert antwort.status_code == 400, antwort.content
    Ticket = apps.get_model("tickets", "Ticket")
    assert not Ticket.objects.filter(title="Ins interne Projekt").exists()  # nichts halb angelegt


def test_aus_heisst_aus(kunde, welt, settings):
    """Ist die Erweiterung aus, gibt es den Projektstand nicht, und ein Projekt am Anliegen wird nicht verknuepft."""
    from core.backend.registry.state import ModuleState, write_state

    Project = apps.get_model("projekte", "Project")
    sichtbar = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"], portal_visible=True)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal.projekte"})))
    assert kunde.get("/api/portal/projects").status_code == 404
    neu = post(kunde, "/api/portal/tickets", {"title": "Ohne Projekt", "project_id": str(sichtbar.id)})
    assert neu.status_code == 200
    # Aus heisst: auch nicht in der Nummer - ohne die Wahl des Kunden kommt es ins Projekt „Support“
    # (`projekte.tickets` ist an).
    support = Project.objects.get(organization=welt["acme"], support=True)
    assert neu.json()["number"].startswith(f"{support.display_id}T"), neu.json()["number"]
    TicketLink = apps.get_model("projekte_tickets", "TicketLink")
    assert not TicketLink.objects.filter(ticket_id=neu.json()["id"], project=sichtbar).exists()


def test_freigegebene_aufgaben_und_meilensteine_papierkorb(kunde, welt):
    """Projekt 0.8: nur freigegebene Aufgaben (Titel, Stand, Frist) und Meilensteine; nie Kommentare; Papierkorb weg."""
    Project = apps.get_model("projekte", "Project")
    Task = apps.get_model("projekte", "Task")
    Milestone = apps.get_model("projekte", "Milestone")
    Comment = apps.get_model("projekte", "TaskComment")
    with acting_as(welt["team"]):
        web = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"], portal_visible=True)
        offen = Milestone.objects.create(project=web, title="Start")
        Milestone.objects.create(project=web, title="Intern", portal_visible=False)
        frei = Task.objects.create(user=welt["team"], project=web, milestone=offen, title="Texte liefern",
                                   description="nur intern", portal_visible=True, status="in_progress",
                                   assigned_to=welt["team"])
        Task.objects.create(user=welt["team"], project=web, title="Preis kalkulieren")
        weg = Task.objects.create(user=welt["team"], project=web, title="Verworfen", done=True)
        Comment.objects.create(task=frei, user=welt["team"], body="Kunde ist langsam")
        weg.delete()
    eins = kunde.get(f"/api/portal/projects/{web.id}").json()
    assert [m["title"] for m in eins["milestones"]] == ["Start"]
    assert eins["tasks"] == [{"id": str(frei.pk), "title": "Texte liefern", "status": "in_progress", "done": False,
                              "due_date": None, "milestone_id": str(offen.pk), "attachments": []}]
    # Gezählt ohne Papierkorb.
    assert (eins["tasks_done"], eins["tasks_total"]) == (0, 2)
    text = json.dumps(eins)
    assert "nur intern" not in text and "langsam" not in text and "Preis" not in text and "ben" not in text
    assert kunde.get("/api/db/projekte_tasks").status_code in (403, 404)
    assert kunde.get("/api/db/projekte_task_comments").status_code in (403, 404)
    with acting_as(welt["team"]):
        web.delete()
    assert kunde.get(f"/api/portal/projects/{web.id}").status_code == 404
    assert kunde.get("/api/portal/projects").json()["projects"] == []


def test_portal_konto_ist_nie_zustaendig(kunde, welt):
    from core.backend.database.errors import DataRuleError

    Project = apps.get_model("projekte", "Project")
    Task = apps.get_model("projekte", "Task")
    portal = get_user_model().objects.get(username="kunde")
    with acting_as(welt["team"]):
        web = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"])
        with pytest.raises(DataRuleError):
            Task.objects.create(user=welt["team"], project=web, title="X", assigned_to=portal)
        with pytest.raises(DataRuleError):
            Project.objects.create(user=welt["team"], name="Y", organization=welt["acme"], owner=portal)


def test_kunde_erreicht_die_wege_des_teams_nicht(kunde, welt):
    """Kommentare, Vorlagen, Verlauf und Papierkorb der Projekte gibt es für ein Portal-Konto nicht."""
    Project = apps.get_model("projekte", "Project")
    Task = apps.get_model("projekte", "Task")
    with acting_as(welt["team"]):
        web = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"], portal_visible=True)
        task = Task.objects.create(user=welt["team"], project=web, title="Texte", portal_visible=True)
    assert post(kunde, f"/api/projekte/tasks/{task.pk}/comments", {"body": "Hallo"}).status_code in (401, 403, 404)
    assert post(kunde, f"/api/projekte/projects/{web.pk}/save-template", {"name": "x"}).status_code in (401, 403, 404)
    assert kunde.get(f"/api/history/projekte_tasks/{task.pk}").status_code in (401, 403, 404)
    assert kunde.get("/api/trash/projekte_projects").status_code in (401, 403, 404)
    assert not apps.get_model("projekte", "TaskComment").objects.exists()


def test_anhaenge_nur_mit_eigener_freigabe(kunde, welt, settings, tmp_path):
    """Projekt 0.9: eine freigegebene Aufgabe gibt ihre Anhänge nicht mit heraus - nur der Schalter je Anhang."""
    from django.core.files.base import ContentFile

    settings.MEDIA_ROOT = tmp_path / "media"
    Project = apps.get_model("projekte", "Project")
    Task = apps.get_model("projekte", "Task")
    Attachment = apps.get_model("projekte", "TaskAttachment")

    def anhang(task, name, frei):
        a = Attachment(task=task, user=welt["team"], name=name, size=4, content_type="application/octet-stream",
                       portal_visible=frei)
        a.file.save(name, ContentFile(b"<h1>x</h1>"), save=True)
        return a

    with acting_as(welt["team"]):
        web = Project.objects.create(user=welt["team"], name="Website", organization=welt["acme"], portal_visible=True)
        fremd = Project.objects.create(user=welt["team"], name="Fremd", organization=welt["fremd"], portal_visible=True)
        frei = Task.objects.create(user=welt["team"], project=web, title="Texte", portal_visible=True)
        intern = Task.objects.create(user=welt["team"], project=web, title="Intern")
        fremde = Task.objects.create(user=welt["team"], project=fremd, title="Fremd", portal_visible=True)
    gezeigt, versteckt = anhang(frei, "angebot.html", True), anhang(frei, "kalkulation.xlsx", False)
    an_interner, an_fremder = anhang(intern, "intern.pdf", True), anhang(fremde, "fremd.pdf", True)
    eins = kunde.get(f"/api/portal/projects/{web.id}").json()
    assert [a["name"] for t in eins["tasks"] for a in t["attachments"]] == ["angebot.html"]
    datei = kunde.get(f"/api/portal/projects/{web.id}/attachments/{gezeigt.pk}")
    assert datei.status_code == 200
    # Keine Seite unserer Adresse: Download, nosniff, sandbox.
    assert datei["Content-Disposition"].startswith("attachment") and datei["X-Content-Type-Options"] == "nosniff"
    assert datei["Content-Security-Policy"] == "sandbox"
    for a, projekt in ((versteckt, web), (an_interner, web), (an_fremder, web), (an_fremder, fremd),
                       (gezeigt, fremd)):
        assert kunde.get(f"/api/portal/projects/{projekt.id}/attachments/{a.pk}").status_code == 404
    # Die Wege des Teams erreicht der Kunde nicht.
    assert kunde.get(f"/api/projekte/attachments/{gezeigt.pk}").status_code in (401, 403, 404)
    assert kunde.get(f"/api/projekte/tasks/{frei.pk}/attachments").status_code in (401, 403, 404)
    assert kunde.get("/api/db/projekte_task_attachments").status_code in (401, 403, 404)
    # Aufgabe zurückgezogen oder im Papierkorb: weg.
    with acting_as(welt["team"]):
        frei.delete()
    assert kunde.get(f"/api/portal/projects/{web.id}/attachments/{gezeigt.pk}").status_code == 404
