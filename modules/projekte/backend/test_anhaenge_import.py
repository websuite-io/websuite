"""
Projekt 0.9: Anhänge an Aufgaben, Meldungen je Konto abschalten, Aufgaben aus CSV, Produkt an Vorlagen.

Je Unternehmen wie `test_aufgaben.py`: anna und bert im ersten, cora nur im zweiten.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.platform.models import Company, CompanyMember, Notification

from . import notify
from .attachments import MAX_BYTES
from .models import Milestone, NotifySettings, Project, ProjectTemplate, Task, TaskAttachment

PASSWORD = "Richtig-2026-x"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def send(client, method, path, body=None):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def upload(client, task, *files):
    return client.post(f"/api/projekte/tasks/{task.pk}/attachments",
                       {"files": [SimpleUploadedFile(name, data) for name, data in files]})


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD, email=f"{n}@x.de") for n in ("anna", "bert", "cora"))
    for user, company in ((anna, erste), (bert, erste), (cora, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        web = Project.objects.create(user=anna, name="Webseite", company=erste, owner=anna,
                                     start_date=timezone.localdate())
        entwurf = Task.objects.create(user=anna, project=web, title="Entwurf", assigned_to=anna)
        fremd = Project.objects.create(user=cora, name="Geheim", company=zweite)
        geheim = Task.objects.create(user=cora, project=fremd, title="Geheim")
    return {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "web": web,
            "entwurf": entwurf, "fremd": fremd, "geheim": geheim}


# --- Anhänge --------------------------------------------------------------------------------------


def test_anhang_hochladen_typ_am_inhalt_und_ausliefern(client, welt):
    login(client, welt["anna"])
    task = welt["entwurf"]
    response = upload(client, task, ("bild.png", PNG), ("seite.html", b"<script>alert(1)</script>"),
                      ("tarnung.pdf", b"<svg onload=alert(1)>"))
    assert response.status_code == 200, response.content
    rows = {row["name"]: row for row in response.json()}
    # Der Typ kommt aus dem Inhalt - nicht aus Name oder Angabe des Browsers.
    assert rows["bild.png"]["content_type"] == "image/png"
    assert rows["seite.html"]["content_type"] == rows["tarnung.pdf"]["content_type"] == "application/octet-stream"
    assert all(row["portal_visible"] is False for row in rows.values())
    bild = client.get(rows["bild.png"]["url"])
    assert bild.status_code == 200 and bild["Content-Disposition"].startswith("inline")
    seite = client.get(rows["seite.html"]["url"])
    assert seite["Content-Disposition"].startswith("attachment") and seite["Content-Type"] == "application/octet-stream"
    for answer in (bild, seite):
        assert answer["X-Content-Type-Options"] == "nosniff" and answer["Content-Security-Policy"] == "sandbox"
    assert client.get(rows["bild.png"]["url"] + "?download=true")["Content-Disposition"].startswith("attachment")
    # Auf der Platte nie mit gefährlicher Endung.
    assert TaskAttachment.objects.get(name="seite.html").file.name.endswith(".bin")
    listed = client.get(f"/api/projekte/tasks/{task.pk}/attachments").json()
    assert sorted(r["name"] for r in listed) == ["bild.png", "seite.html", "tarnung.pdf"]
    # Über /api/db nur lesbar.
    assert client.get(f"/api/db/projekte_task_attachments?task_id=eq.{task.pk}").status_code == 200
    assert send(client, "post", "/api/db/projekte_task_attachments", {"task_id": str(task.pk), "name": "x"}).status_code == 405


def test_anhang_grenzen(client, welt, monkeypatch):
    from . import attachments

    login(client, welt["anna"])
    assert upload(client, welt["entwurf"], ("leer.txt", b"")).status_code == 400
    monkeypatch.setattr(attachments, "MAX_BYTES", 10)
    assert upload(client, welt["entwurf"], ("gross.txt", b"x" * 11)).status_code == 400
    monkeypatch.setattr(attachments, "MAX_FILES", 1)
    assert upload(client, welt["entwurf"], ("a.txt", b"a")).status_code == 200
    assert upload(client, welt["entwurf"], ("b.txt", b"b")).status_code == 400
    # Viel zu gross: 413, bevor Django den Rumpf liest.
    response = client.post(f"/api/projekte/tasks/{welt['entwurf'].pk}/attachments", data=b"x",
                           content_type="multipart/form-data; boundary=x",
                           CONTENT_LENGTH=str(MAX_BYTES * 20))
    assert response.status_code == 413


def test_anhang_nur_im_eigenen_unternehmen(client, welt):
    login(client, welt["cora"])
    assert upload(client, welt["geheim"], ("geheim.txt", b"geheim")).status_code == 200
    geheim = TaskAttachment.objects.get(name="geheim.txt")
    login(client, welt["anna"])
    # Fremde Aufgabe und fremder Anhang: gibt es nicht.
    assert upload(client, welt["geheim"], ("x.txt", b"x")).status_code == 404
    assert client.get(f"/api/projekte/tasks/{welt['geheim'].pk}/attachments").status_code == 404
    assert client.get(f"/api/projekte/attachments/{geheim.pk}").status_code == 404
    assert send(client, "patch", f"/api/projekte/attachments/{geheim.pk}", {"portal_visible": True}).status_code == 404
    assert send(client, "delete", f"/api/projekte/attachments/{geheim.pk}").status_code == 404
    assert client.get("/api/db/projekte_task_attachments").json() == []
    geheim.refresh_from_db()
    assert geheim.portal_visible is False


def test_anhang_freigeben_entfernen_und_papierkorb(client, welt):
    login(client, welt["bert"])
    row = upload(client, welt["entwurf"], ("plan.pdf", b"%PDF-1.4 x")).json()[0]
    login(client, welt["anna"])
    shown = send(client, "patch", f"/api/projekte/attachments/{row['id']}", {"portal_visible": True})
    assert shown.status_code == 200 and shown.json()["portal_visible"] is True
    # Entfernen nur, wer hochlud (oder ein Administrator).
    assert send(client, "delete", f"/api/projekte/attachments/{row['id']}").status_code == 403
    # Aufgabe im Papierkorb: der Anhang ist weg, kommt mit ihr zurück.
    with acting_as(welt["anna"]):
        welt["entwurf"].delete()
    assert client.get(row["url"]).status_code == 404
    from core.backend.database.trash import restore

    restore(Task, [welt["entwurf"].pk])
    assert client.get(row["url"]).status_code == 200
    login(client, welt["bert"])
    assert send(client, "delete", f"/api/projekte/attachments/{row['id']}").status_code == 200
    assert not TaskAttachment.all_objects.exists()


def test_sicherung_nimmt_anhaenge_mit(welt):
    from .backup_io import ProjekteBackup

    attachment = TaskAttachment(task=welt["entwurf"], user=welt["anna"], name="plan.pdf", size=9,
                                content_type="application/pdf", portal_visible=True)
    from django.core.files.base import ContentFile

    attachment.file.save("plan.pdf", ContentFile(b"%PDF-1.4 x"), save=True)
    backup = ProjekteBackup()
    assert "projekte_task_attachments" in backup.tables()
    files = dict(backup.files(welt["anna"]))
    assert attachment.file.name in files
    assert backup.file_stats(welt["anna"]) == (1, 9)
    row = {"id": str(attachment.pk), "task_id": str(welt["entwurf"].pk), "file": attachment.file.name,
           "name": "plan.html", "portal_visible": True, "user_id": welt["anna"].pk}
    TaskAttachment.all_objects.all().delete()
    written = []
    result = backup.restore(welt["anna"], {"projekte_task_attachments": [row]},
                            lambda path: b"<html>" if path == row["file"] else None, written)
    restored = TaskAttachment.objects.get(pk=attachment.pk)
    # Der Typ aus dem Inhalt, nie aus der Datei.
    assert result["Anhänge"] == 1 and restored.content_type == "application/octet-stream" and written


# --- Meldungen je Konto abschalten ------------------------------------------------------------------


def test_meldungen_je_konto_abschalten(client, welt):
    login(client, welt["bert"])
    assert client.get("/api/projekte/notifications").json() == {"assigned": True, "commented": True, "due": True}
    saved = send(client, "put", "/api/projekte/notifications", {"assigned": False, "due": False, "fremd": True})
    assert saved.json() == {"assigned": False, "commented": True, "due": False}
    login(client, welt["anna"])
    # Nur das eigene Konto.
    assert client.get("/api/projekte/notifications").json()["assigned"] is True
    with acting_as(welt["anna"]):
        task = Task.objects.create(user=welt["anna"], project=welt["web"], title="Texte", assigned_to=welt["bert"],
                                   due_date=timezone.localdate())
    assert not Notification.objects.filter(user=welt["bert"]).exists()
    notify.due_tasks()
    assert not Notification.objects.filter(user=welt["bert"], key="projekte.notify.due").exists()
    # Kommentiert bleibt an.
    with acting_as(welt["anna"]):
        task.assigned_to = welt["bert"]
        task.save()
    assert send(client, "post", f"/api/projekte/tasks/{task.pk}/comments", {"body": "Bitte ansehen"}).status_code == 200
    assert Notification.objects.filter(user=welt["bert"], key="projekte.notify.commented").count() == 1
    NotifySettings.objects.filter(user=welt["bert"]).update(due=True)
    notify.due_tasks()
    assert Notification.objects.filter(user=welt["bert"], key="projekte.notify.due").count() == 1


# --- Import aus CSV -------------------------------------------------------------------------------------


def run_import(client, csv: str, mapping: dict, **extra):
    data = {"file": SimpleUploadedFile("aufgaben.csv", csv.encode()), "mapping": json.dumps(mapping), **extra}
    return client.post("/api/imports/projekte.tasks/run", data)


def test_import_der_aufgaben(client, welt):
    login(client, welt["anna"])
    imports = client.get("/api/imports").json()["items"]
    assert "projekte.tasks" in [i["name"] for i in imports]
    analysis = client.post("/api/imports/projekte.tasks/analyze", {"file": SimpleUploadedFile(
        "a.csv", "Projekt;Aufgabe;Zuständig;Frist;Status;Meilenstein;Portal\n".encode())}).json()
    mapping = analysis["mapping"]
    assert set(mapping.values()) == {"project", "title", "assigned_to", "due_date", "status", "milestone", "portal_visible"}
    csv = ("Projekt;Aufgabe;Zuständig;Frist;Status;Meilenstein;Portal\n"
           f"{welt['web'].display_id};Texte schreiben;bert@x.de;30.11.2026;In Arbeit;Inhalt;ja\n"
           "Webseite;Bilder;;2026-12-01;done;Inhalt;nein\n"
           "Webseite;Kunde zuteilen;cora;;;;\n"          # cora: nicht im Team dieses Unternehmens
           "Geheim;Einschleusen;;;;;\n"                  # fremdes Projekt: gibt es nicht
           "Webseite;Entwurf;;;;;\n"                     # Dublette
           "Webseite;Kaputt;;31.02.2026;;;\n")
    report = run_import(client, csv, mapping).json()
    assert report["counts"] == {"created": 2, "updated": 0, "skipped": 1, "failed": 3}, report
    texte = Task.objects.get(title="Texte schreiben")
    assert (texte.assigned_to, texte.status, str(texte.due_date), texte.portal_visible) == (
        welt["bert"], "in_progress", "2026-11-30", True)
    bilder = Task.objects.get(title="Bilder")
    assert bilder.done and bilder.milestone == texte.milestone and texte.milestone.title == "Inhalt"
    assert Milestone.objects.filter(project=welt["web"], title="Inhalt").count() == 1
    assert not Task.objects.filter(title__in=("Kunde zuteilen", "Einschleusen", "Kaputt")).exists()
    assert not Task.objects.filter(project=welt["fremd"], title="Einschleusen").exists()
    # Ergänzen füllt nur leere Felder.
    report = run_import(client, "Projekt;Aufgabe;Zuständig\nWebseite;Bilder;anna\n",
                        {"0": "project", "1": "title", "2": "assigned_to"}, duplicates="update").json()
    assert report["counts"]["updated"] == 1
    bilder.refresh_from_db()
    assert bilder.assigned_to == welt["anna"]


def test_import_ohne_schreibrecht_nicht(client, welt):
    """cora sieht das Projekt des ersten Unternehmens nicht - auch nicht über den Import."""
    login(client, welt["cora"])
    report = run_import(client, "Projekt;Aufgabe\nWebseite;X\n", {"0": "project", "1": "title"}).json()
    assert report["counts"]["failed"] == 1 and not Task.objects.filter(title="X").exists()


# --- Vorlagen: Einträge bearbeiten, Produkt --------------------------------------------------------------


def test_vorlage_eintraege_bearbeiten(client, welt):
    login(client, welt["anna"])
    with acting_as(welt["anna"]):
        template = ProjectTemplate.objects.create(user=welt["anna"], company=welt["erste"], name="Webseite")
    items = [{"title": "Konzept", "offset_days": 7, "portal_visible": False,
              "tasks": [{"title": "Briefing", "description": "mit Kunde", "offset_days": 2}, {"title": ""}]},
             {"title": "", "tasks": [{"title": "Lose", "offset_days": "x", "fremd": "weg"}]}]
    row = send(client, "patch", f"/api/db/projekte_templates?id=eq.{template.pk}", {"items": items}).json()[0]
    assert row["items"] == [
        {"title": "Konzept", "offset_days": 7, "portal_visible": False,
         "tasks": [{"title": "Briefing", "description": "mit Kunde", "offset_days": 2}]},
        {"title": "", "offset_days": None, "portal_visible": True,
         "tasks": [{"title": "Lose", "description": "", "offset_days": None}]}]
    assert send(client, "patch", f"/api/db/projekte_templates?id=eq.{template.pk}", {"items": "kaputt"}).status_code == 400
    # Fremdes Unternehmen: die Vorlage gibt es nicht.
    login(client, welt["cora"])
    assert send(client, "patch", f"/api/db/projekte_templates?id=eq.{template.pk}", {"name": "x"}).json() == []


def test_vorlage_nur_mit_einem_produkt_das_es_gibt(welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    with pytest.raises(DataRuleError):
        ProjectTemplate.objects.create(user=welt["anna"], company=welt["erste"], name="X",
                                       product_id="00000000-0000-0000-0000-000000000009")
    # Ohne `projekte.leistungen`: kein Produkt, auch nicht beim Speichern aus einem Projekt.
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.leistungen"})))
    from .templates import from_project

    assert from_project(welt["web"], "Kopie", welt["anna"]).product_id is None
