"""
Projekt 0.8: Aufgaben mit Status, Zuständigem aus dem Team und Frist, Kommentare, Meldungen, Vorlagen,
Verlauf und Papierkorb, Suche, MCP - über `/api/db`, `/api/projekte`, `/api/history`, `/api/trash`.

Je Unternehmen: zwei Unternehmen, anna nur im ersten, cora nur im zweiten (wie `projekte.tickets`).
"""

import json
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.platform.models import Company, CompanyMember, Notification
from core.backend.registry import MCP_TOOLS, McpToolError

from . import notify
from .models import Milestone, Project, ProjectTemplate, Task, TaskComment
from .search import search
from .templates import MAX_MILESTONES, clean_items

PASSWORD = "Richtig-2026-x"


def send(client, method, path, body=None):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


@pytest.fixture
def welt(db):
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "bert", "cora"))
    for user, company in ((anna, erste), (bert, erste), (cora, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        web = Project.objects.create(user=anna, name="Webseite", company=erste, owner=anna,
                                     start_date=timezone.localdate())
        phase = Milestone.objects.create(user=anna, project=web, title="Konzept", position=0,
                                         due_date=web.start_date + timedelta(days=7))
        entwurf = Task.objects.create(user=anna, project=web, milestone=phase, title="Entwurf", assigned_to=anna)
        fremd = Project.objects.create(user=cora, name="Geheim", company=zweite)
    return {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "web": web,
            "phase": phase, "entwurf": entwurf, "fremd": fremd}


# --- Status und Board ---------------------------------------------------------------------------


def test_status_und_abhaken_passen_zusammen(client, welt):
    login(client, welt["anna"])
    task = str(welt["entwurf"].pk)
    row = send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"status": "done"}).json()[0]
    assert (row["status"], row["done"]) == ("done", True) and row["done_at"]
    row = send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"done": False}).json()[0]
    assert (row["status"], row["done"]) == ("open", False) and row["done_at"] is None
    row = send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"status": "in_progress", "position": 3}).json()[0]
    assert (row["status"], row["done"], row["position"]) == ("in_progress", False, 3)
    assert send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"status": "kaputt"}).status_code == 400
    # Neu und abgehakt: erledigt.
    neu = send(client, "post", "/api/db/projekte_tasks", {"project_id": str(welt["web"].pk), "title": "X", "done": True}).json()[0]
    assert neu["status"] == "done"
    # Für „Meine Aufgaben“: das Projekt steht an der Aufgabe.
    assert (row["project_name"], row["project_display_id"]) == ("Webseite", welt["web"].display_id)


# --- Zuständig nur aus dem Team -------------------------------------------------------------------


def test_zustaendig_nur_aus_dem_team_des_unternehmens(client, welt):
    login(client, welt["anna"])
    task = str(welt["entwurf"].pk)
    # cora gehört nur zum zweiten Unternehmen - nicht zuteilbar, auf keinem Weg.
    response = send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"assigned_to_id": welt["cora"].pk})
    assert response.status_code == 400 and "Team" in response.json()["detail"]
    response = send(client, "patch", f"/api/db/projekte_projects?id=eq.{welt['web'].pk}", {"owner_id": welt["cora"].pk})
    assert response.status_code == 400
    assert send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"assigned_to_id": welt["bert"].pk}).status_code == 200
    with pytest.raises(DataRuleError):
        Task.objects.create(user=welt["anna"], project=welt["web"], title="Y", assigned_to=welt["cora"])
    # MCP: dieselbe Prüfung.
    with pytest.raises(McpToolError):
        MCP_TOOLS["projekte_update_task"].handler(welt["anna"], {"task_id": task, "assigned_to": "cora"})
    # Eine alte Zuteilung bleibt beim Speichern anderer Felder stehen.
    Task._base_manager.filter(pk=task).update(assigned_to=welt["cora"])
    assert send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"title": "Neu"}).status_code == 200


# --- Kommentare -------------------------------------------------------------------------------------


def test_kommentare_nur_im_team_und_nur_eigene_loeschen(client, welt):
    task = welt["entwurf"]
    login(client, welt["bert"])
    response = send(client, "post", f"/api/projekte/tasks/{task.pk}/comments", {"body": "Bitte bis Freitag"})
    assert response.status_code == 200, response.content
    comment = response.json()
    assert send(client, "post", f"/api/projekte/tasks/{task.pk}/comments", {"body": "  "}).status_code == 400
    rows = client.get(f"/api/db/projekte_task_comments?task_id=eq.{task.pk}").json()
    assert [r["body"] for r in rows] == ["Bitte bis Freitag"]
    # Nur lesbar über /api/db.
    assert send(client, "post", "/api/db/projekte_task_comments", {"task_id": str(task.pk), "body": "x"}).status_code == 405
    # anna (zuständig und verantwortlich) bekommt eine Meldung, bert (der schrieb) nicht.
    assert Notification.objects.filter(user=welt["anna"], key="projekte.notify.commented").count() == 1
    assert not Notification.objects.filter(user=welt["bert"]).exists()
    # Anderes Unternehmen: die Aufgabe gibt es nicht, den Kommentar auch nicht.
    login(client, welt["cora"])
    assert send(client, "post", f"/api/projekte/tasks/{task.pk}/comments", {"body": "x"}).status_code == 404
    assert client.get("/api/db/projekte_task_comments").json() == []
    assert send(client, "delete", f"/api/projekte/comments/{comment['id']}").status_code == 404
    # anna darf berts Kommentar nicht löschen, bert schon.
    login(client, welt["anna"])
    assert send(client, "delete", f"/api/projekte/comments/{comment['id']}").status_code == 403
    login(client, welt["bert"])
    assert send(client, "delete", f"/api/projekte/comments/{comment['id']}").status_code == 200
    assert not TaskComment.objects.exists()


def test_kommentar_einer_aufgabe_im_papierkorb_ist_weg(client, welt):
    task = welt["entwurf"]
    TaskComment.objects.create(task=task, user=welt["anna"], body="Notiz")
    login(client, welt["anna"])
    assert len(client.get("/api/db/projekte_task_comments").json()) == 1
    assert send(client, "delete", f"/api/db/projekte_projects?id=eq.{welt['web'].pk}").status_code in (200, 204)
    assert client.get("/api/db/projekte_task_comments").json() == []
    assert send(client, "post", f"/api/projekte/tasks/{task.pk}/comments", {"body": "x"}).status_code == 404


# --- Meldungen ---------------------------------------------------------------------------------------


def test_zuteilen_meldet_nur_anderen(client, welt):
    login(client, welt["anna"])
    task = str(welt["entwurf"].pk)
    send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task}", {"assigned_to_id": welt["bert"].pk})
    note = Notification.objects.get(user=welt["bert"], key="projekte.notify.assigned")
    assert note.href == f"/projekte/projekt/{welt['web'].pk}?aufgabe={task}" and note.params["title"] == "Entwurf"
    # Selbst genommen: keine Meldung.
    login(client, welt["bert"])
    neu = send(client, "post", "/api/db/projekte_tasks",
               {"project_id": str(welt["web"].pk), "title": "Selbst", "assigned_to_id": welt["bert"].pk})
    assert neu.status_code == 201 or neu.status_code == 200
    assert Notification.objects.filter(user=welt["bert"], key="projekte.notify.assigned").count() == 1


def test_faellige_aufgaben_einmal_je_frist(welt):
    task = welt["entwurf"]
    Task.objects.filter(pk=task.pk).update(due_date=timezone.localdate() - timedelta(days=1))
    Task.objects.create(user=welt["anna"], project=welt["web"], title="Später", assigned_to=welt["anna"],
                        due_date=timezone.localdate() + timedelta(days=3))
    Task.objects.create(user=welt["anna"], project=welt["web"], title="Fertig", assigned_to=welt["anna"],
                        due_date=timezone.localdate(), done=True)
    assert notify.due_tasks() == "1"
    assert notify.due_tasks() == "0"
    assert Notification.objects.filter(user=welt["anna"], key="projekte.notify.due").count() == 1
    # Eine neue Frist meldet sich wieder.
    Task.objects.filter(pk=task.pk).update(due_date=timezone.localdate())
    assert notify.due_tasks() == "1"
    # Im Papierkorb: keine Meldung.
    Task.objects.filter(pk=task.pk).update(due_date=timezone.localdate() - timedelta(days=5))
    welt["web"].delete()
    assert notify.due_tasks() == "0"


# --- Vorlagen -----------------------------------------------------------------------------------------


def test_vorlage_aus_projekt_und_wieder_anwenden(client, welt):
    login(client, welt["anna"])
    Task.objects.create(user=welt["anna"], project=welt["web"], title="Lose Aufgabe",
                        due_date=welt["web"].start_date + timedelta(days=2))
    web = welt["web"]
    response = send(client, "post", f"/api/projekte/projects/{web.pk}/save-template", {"name": "Webseite klein"})
    assert response.status_code == 200, response.content
    template = ProjectTemplate.objects.get(pk=response.json()["id"])
    assert template.company_id == welt["erste"].pk
    assert [e["title"] for e in template.items] == ["Konzept", ""]
    assert template.items[0]["offset_days"] == 7 and template.items[1]["tasks"][0]["offset_days"] == 2
    neu = send(client, "post", "/api/db/projekte_projects", {"name": "Shop", "start_date": "2027-01-04"}).json()[0]
    result = send(client, "post", f"/api/projekte/projects/{neu['id']}/template", {"template_id": str(template.pk)})
    assert result.json() == {"milestones": 1, "tasks": 2}
    milestone = Milestone.objects.get(project_id=neu["id"])
    assert (milestone.title, milestone.due_date.isoformat()) == ("Konzept", "2027-01-11")
    assert sorted(Task.objects.filter(project_id=neu["id"]).values_list("title", flat=True)) == ["Entwurf", "Lose Aufgabe"]
    # Über /api/db lesbar, im zweiten Unternehmen nicht.
    assert [t["name"] for t in client.get("/api/db/projekte_templates").json()] == ["Webseite klein"]
    login(client, welt["cora"])
    assert client.get("/api/db/projekte_templates").json() == []
    fremd = welt["fremd"]
    assert send(client, "post", f"/api/projekte/projects/{fremd.pk}/template",
                {"template_id": str(template.pk)}).status_code == 404
    assert send(client, "post", f"/api/projekte/projects/{web.pk}/save-template", {}).status_code == 404


def test_vorlage_passt_nur_zum_unternehmen_des_projekts(client, welt):
    """Wer zwei Unternehmen sieht, wendet eine Vorlage des einen nicht auf ein Projekt des anderen an."""
    CompanyMember.objects.create(user=welt["bert"], company=welt["zweite"])
    template = ProjectTemplate.objects.create(name="A", company=welt["erste"], items=[{"title": "M", "tasks": []}])
    login(client, welt["bert"])
    assert send(client, "post", f"/api/projekte/projects/{welt['fremd'].pk}/template",
                {"template_id": str(template.pk)}).status_code == 404


def test_vorlage_prueft_ihre_eintraege(welt):
    assert clean_items([{"title": " M ", "tasks": [{"title": "T", "offset_days": "x", "boese": 1}, {"title": ""}]}]) == [
        {"title": "M", "offset_days": None, "portal_visible": True,
         "tasks": [{"title": "T", "description": "", "offset_days": None}]}]
    with pytest.raises(DataRuleError):
        clean_items([{"title": "M"}] * (MAX_MILESTONES + 1))
    with pytest.raises(DataRuleError):
        clean_items("kein Text")


# --- Papierkorb und Verlauf ---------------------------------------------------------------------------


def test_projekt_in_den_papierkorb_und_zurueck(client, welt):
    login(client, welt["anna"])
    web = welt["web"]
    assert send(client, "delete", f"/api/db/projekte_projects?id=eq.{web.pk}").status_code in (200, 204)
    assert client.get("/api/db/projekte_projects").json() == []
    assert client.get("/api/db/projekte_tasks").json() == []
    assert client.get("/api/db/projekte_milestones").json() == []
    assert Task.all_objects.filter(project=web, deleted_at__isnull=False).count() == 1
    # Die Nummer bleibt vergeben.
    neu = send(client, "post", "/api/db/projekte_projects", {"name": "Neu"}).json()[0]
    assert neu["number"] > web.number
    trash = client.get("/api/trash/projekte_projects").json()
    assert [r["id"] for r in trash["rows"]] == [str(web.pk)]
    # Eine Aufgabe allein kommt nicht zurück, solange ihr Projekt im Papierkorb liegt.
    assert send(client, "post", "/api/trash/projekte_tasks/restore",
                {"ids": [str(welt["entwurf"].pk)]}).status_code == 409
    assert send(client, "post", "/api/trash/projekte_projects/restore", {"ids": [str(web.pk)]}).json() == {"restored": 1}
    assert [t["title"] for t in client.get(f"/api/db/projekte_tasks?project_id=eq.{web.pk}").json()] == ["Entwurf"]
    assert len(client.get(f"/api/db/projekte_milestones?project_id=eq.{web.pk}").json()) == 1
    # Fremdes Unternehmen: nichts zu holen.
    welt["fremd"].delete()
    assert send(client, "post", "/api/trash/projekte_projects/restore",
                {"ids": [str(welt["fremd"].pk)]}).json().get("restored", 0) == 0
    assert Project.all_objects.get(pk=welt["fremd"].pk).in_trash


def test_support_im_papierkorb_kommt_zurueck(welt):
    from .models import support_project

    org = apps.get_model("crm", "Organization").objects.create(user=welt["anna"], name="Acme", company=welt["erste"])
    support = support_project(org.pk, welt["erste"].pk)
    support.delete()
    again = support_project(org.pk, welt["erste"].pk)
    assert again.pk == support.pk and not again.in_trash


def test_verlauf_der_aufgabe(client, welt):
    login(client, welt["anna"])
    task = welt["entwurf"]
    send(client, "patch", f"/api/db/projekte_tasks?id=eq.{task.pk}", {"status": "waiting", "assigned_to_id": welt["bert"].pk})
    entries = client.get(f"/api/history/projekte_tasks/{task.pk}").json()["entries"]
    changes = {e["field"]: (e["old"], e["new"]) for e in entries if e["field"]}
    assert changes["status"] == ("open", "waiting")
    assert "assigned_to" in changes or "assigned_to_id" in changes
    login(client, welt["cora"])
    assert client.get(f"/api/history/projekte_tasks/{task.pk}").status_code == 404


# --- Suche und MCP -----------------------------------------------------------------------------------------


def test_suche_nur_im_eigenen_unternehmen(welt):
    hits = search(welt["anna"], "Entwurf", 10)
    assert [h["kind"] for h in hits] == ["projekte.search.task"]
    assert [h["title"] for h in search(welt["anna"], "Webseite", 10)] == ["Webseite"]
    assert search(welt["anna"], "Geheim", 10) == []
    assert search(welt["cora"], "Entwurf", 10) == []


def test_mcp_aufgaben(welt):
    anna = welt["anna"]
    run = lambda name, args, user=anna: MCP_TOOLS[name].handler(user, args)  # noqa: E731
    task = run("projekte_add_task", {"project_id": welt["web"].display_id, "title": "Texte", "assigned_to": "bert",
                                     "due_date": "2027-02-01", "status": "in_progress"})
    assert (task["assigned_to"], task["status"], task["due_date"]) == ("bert", "in_progress", "2027-02-01")
    with pytest.raises(McpToolError):
        run("projekte_add_task", {"project_id": welt["web"].display_id, "title": "X", "assigned_to": "cora"})
    with pytest.raises(McpToolError):
        run("projekte_add_task", {"project_id": welt["web"].display_id, "title": "X", "due_date": "morgen"})
    done = run("projekte_update_task", {"task_id": task["id"], "status": "done"})
    assert done["done"] is True
    mine = run("projekte_my_tasks", {})
    assert [t["title"] for t in mine["tasks"]] == ["Entwurf"]
    run("projekte_comment_task", {"task_id": task["id"], "body": "Passt"})
    assert TaskComment.objects.filter(task_id=task["id"]).count() == 1
    # Das zweite Unternehmen sieht nichts davon.
    with pytest.raises(McpToolError):
        run("projekte_comment_task", {"task_id": task["id"], "body": "x"}, welt["cora"])
    with pytest.raises(McpToolError):
        run("projekte_update_task", {"task_id": task["id"], "title": "x"}, welt["cora"])
    template = ProjectTemplate.objects.create(name="Server", company=welt["erste"],
                                              items=[{"title": "Planung", "tasks": [{"title": "Angebot"}]}])
    assert [t["name"] for t in run("projekte_templates", {})["templates"]] == ["Server"]
    assert run("projekte_templates", {}, welt["cora"])["templates"] == []
    created = run("projekte_create", {"name": "Neuer Server", "template_id": str(template.pk)})
    assert created["tasks_open"] == 1
    with pytest.raises(McpToolError):
        run("projekte_create", {"name": "Fremd", "template_id": str(template.pk)}, welt["cora"])
