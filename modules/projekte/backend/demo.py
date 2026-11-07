"""
Demo-Daten der Projekte (Core 1.3.7) - je Kunde aus dem CRM ein bis zwei Projekte mit
Meilensteinen und Aufgaben (laufend, geplant, abgeschlossen; manche im Kunden-Portal freigegeben)
und das Projekt „Support“, in das Tickets ohne Projekt kommen. Seit Projekt 0.8: Aufgaben mit
Status fuer das Board, Fristen (einige ueberfaellig), Kommentaren, im Portal freigegebenen Aufgaben,
und die Vorlagen je Unternehmen. Geloescht wird mit der Vorgabe (alle
Zeilen des Moduls, auch der Zaehler - so beginnen die Nummern beim Zuruecksetzen wieder gleich).
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.database.actor import acting_as
from core.backend.i18n import tr_later

from .models import Milestone, Project, ProjectTemplate, Task, TaskComment, support_project

#: Name, Beschreibung, Meilensteine als (Titel, Aufgaben).
TEMPLATES = [
    ("Neue Webseite", "Relaunch mit neuem Design, Texten und Kontaktformular.",
     [("Konzept", ["Seitenstruktur abstimmen", "Texte sammeln"]),
      ("Gestaltung", ["Entwurf Startseite", "Entwurf Unterseiten"]),
      ("Start", ["Inhalte einpflegen", "Domain umstellen"])]),
    ("Umstellung auf neue Rechner", "Vier Arbeitsplätze tauschen, Daten übernehmen, Drucker einrichten.",
     [("Bestandsaufnahme", ["Geräte erfassen", "Software-Liste"]),
      ("Austausch", ["Rechner einrichten", "Daten übernehmen", "Alte Geräte löschen"])]),
    ("Schulung Team", "Zwei halbe Tage zu Office und Ablage.",
     [("Vorbereitung", ["Termine finden", "Unterlagen"]), ("Durchführung", ["Termin 1", "Termin 2"])]),
    ("Server-Erneuerung", "Neuer Server im Büro mit Sicherung außer Haus.",
     [("Planung", ["Angebot", "Bestellung"]), ("Einrichtung", ["Server aufbauen", "Sicherung testen"]),
      ("Übergabe", ["Dokumentation", "Einweisung"])]),
]


#: Beschreibungen einiger Aufgaben - so sieht das Sheet der Aufgabe nicht leer aus.
DETAILS = {
    "Seitenstruktur abstimmen": "Startseite, Leistungen, Über uns, Kontakt - mit dem Kunden im Termin festlegen.",
    "Texte sammeln": "Der Kunde liefert Texte und Fotos; fehlende Texte schreiben wir.",
    "Rechner einrichten": "Image aufspielen, Konten anlegen, Drucker verbinden.",
    "Sicherung testen": "Eine Datei löschen und aus der Sicherung außer Haus zurückholen.",
    "Termine finden": "Zwei halbe Tage, möglichst nicht montags.",
}

#: Kommentare an der laufenden Aufgabe.
COMMENTS = [
    "Kunde hat zugesagt, bis Freitag zu liefern.",
    "Rückfrage beim Kunden gestellt, warte auf Antwort.",
    "Erster Entwurf liegt im Ordner, bitte drüberschauen.",
]


def create(context) -> dict:
    rng = context.random("projekte")
    today = context.now.date()
    customers = [o for o in context.results.get("crm", {}).get("organizations", []) if o["status"] == "kunde"]
    projects = 0
    with acting_as(context.team):
        for org in customers:
            support_project(org["id"], org["company_id"])
            for name, description, milestones in rng.sample(TEMPLATES, rng.randint(1, 2)):
                status = rng.choice([Project.ACTIVE, Project.ACTIVE, Project.PLANNED, Project.DONE])
                start = today - timedelta(days=rng.randint(10, 80))
                project = Project.objects.create(
                    user=context.team, organization_id=org["id"], company_id=org["company_id"], name=name,
                    description=description, status=status, start_date=start,
                    due_date=start + timedelta(days=rng.randint(30, 90)),
                    owner=rng.choice([context.admin, context.team]), portal_visible=rng.random() < 0.7,
                )
                done_until = len(milestones) if status == Project.DONE else (
                    0 if status == Project.PLANNED else rng.randint(0, len(milestones) - 1))
                for position, (title, tasks) in enumerate(milestones):
                    milestone = Milestone.objects.create(
                        user=context.team, project=project, title=title, position=position,
                        due_date=start + timedelta(days=14 * (position + 1)), done=position < done_until)
                    for index, task in enumerate(tasks):
                        done = position < done_until
                        current = position == done_until and status == Project.ACTIVE
                        state = Task.DONE if done else (rng.choice([Task.IN_PROGRESS, Task.WAITING, Task.OPEN])
                                                        if current else Task.OPEN)
                        due = milestone.due_date - timedelta(days=rng.randint(0, 5))
                        row = Task.objects.create(
                            user=context.team, project=project, milestone=milestone, title=task,
                            description=DETAILS.get(task, ""), position=position * 10 + index, status=state,
                            start_date=start + timedelta(days=14 * position), due_date=due,
                            portal_visible=index == 0, assigned_to=rng.choice([context.admin, context.team]))
                        if current and index == 0:
                            TaskComment.objects.create(task=row, user=context.admin, body=rng.choice(COMMENTS))
                projects += 1
        for company_id in sorted({str(o["company_id"]) for o in customers}):
            for name, description, milestones in TEMPLATES[:2]:
                ProjectTemplate.objects.create(
                    user=context.admin, company_id=company_id, name=name, description=description,
                    items=[{"title": title, "offset_days": 14 * (n + 1),
                            "tasks": [{"title": task, "description": DETAILS.get(task, ""), "offset_days": 14 * n + 7}
                                      for task in tasks]}
                           for n, (title, tasks) in enumerate(milestones)])
    if getattr(context, "scale", 1) > 1:
        projects += bulk(context, BULK_PER_SCALE * context.scale)
    return {"summary": tr_later("{projects} Projekte, {support} Support-Projekte", projects=projects, support=len(customers))}


#: Je Faktor (`DemoContext.scale`, Core 1.3.8) so viele Projekte mehr - `--scale 1000` gibt 20 000, je mit
#: drei Aufgaben (60 000).
BULK_PER_SCALE = 20
BATCH = 2000


def bulk(context, count: int) -> int:
    """Masse fuer den Leistungstest - mit `bulk_create`, an den Organisationen der Masse des CRM."""
    from django.db.models import Max

    rng = context.random("projekte.bulk")
    today = context.now.date()
    orgs = context.results.get("crm", {}).get("bulk") or context.results.get("crm", {}).get("organizations", [])
    if not orgs:
        return 0
    users = [context.admin, context.team]
    statuses = [Project.ACTIVE, Project.ACTIVE, Project.PLANNED, Project.DONE]
    start = (Project.objects.aggregate(m=Max("number"))["m"] or 0) + 1000
    for offset in range(0, count, BATCH):
        projects = []
        for index in range(offset, min(count, offset + BATCH)):
            org = orgs[(index * 7) % len(orgs)]
            name, description, _milestones = TEMPLATES[index % len(TEMPLATES)]
            begin = today - timedelta(days=rng.randint(0, 700))
            projects.append(Project(
                user=users[index % 2], organization_id=org["id"], company_id=org["company_id"], name=name,
                description=description, status=rng.choice(statuses), start_date=begin,
                due_date=begin + timedelta(days=rng.randint(30, 120)), owner=users[(index // 2) % 2],
                portal_visible=index % 3 == 0, number=start + index, display_id=f"P{start + index}"))
        Project.objects.bulk_create(projects)
        Task.objects.bulk_create([
            Task(user=project.user, project=project, title=title, position=n, done=project.status == Project.DONE,
                 assigned_to=users[n % 2])
            for project in projects for n, title in enumerate(("Planen", "Umsetzen", "Abnehmen"))])
    return count
