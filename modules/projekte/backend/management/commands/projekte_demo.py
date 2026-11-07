"""
Demo-Daten fuer die Projekte: `manage.py projekte_demo --organization <id> --user <team>`.

Zwei Projekte einer Organisation: eines laeuft und ist im Kunden-Portal freigegeben (Meilensteine,
Aufgaben, ein Teil erledigt), eines bleibt intern - so sieht man, dass der Kunde nur Freigegebenes
sieht. Ein zweiter Lauf legt nichts doppelt an (Name je Organisation).
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.backend.database.actor import acting_as
from modules.crm.public import organization_summary

from ...models import Milestone, Project, Task

#: Name, Beschreibung, Status, im Portal, Meilensteine als (Titel, Tage bis faellig, erledigt, Aufgaben als (Titel, erledigt)).
DEMO = [
    ("Neues Kassensystem in allen Filialen",
     "Umstellung der drei Filialen auf das neue Kassensystem, mit Schulung des Verkaufsteams.",
     Project.ACTIVE, True,
     [("Planung und Bestellung", -14, True, [("Bedarf je Filiale aufnehmen", True), ("Geräte bestellen", True)]),
      ("Einrichtung Filiale Mitte", 3, False, [("Kassen aufbauen", True), ("Artikelstamm übernehmen", False)]),
      ("Schulung und Start", 21, False, [("Schulung Verkaufsteam", False), ("Start aller Filialen", False)])]),
    ("Interne Kalkulation Wartungsvertrag",
     "Nur für das Team - erscheint nicht im Kunden-Portal.",
     Project.PLANNED, False,
     [("Angebot vorbereiten", 10, False, [("Stunden schätzen", False)])]),
]


class Command(BaseCommand):
    help = "Legt Demo-Projekte einer Organisation an (eines im Kunden-Portal, eines intern)."

    def add_arguments(self, parser):
        parser.add_argument("--organization", required=True, help="Kennung der Organisation im CRM")
        parser.add_argument("--user", required=True, help="Benutzername aus dem Team")

    def handle(self, *args, **options):
        organization = organization_summary(options["organization"])
        if organization is None:
            raise CommandError(f"Keine Organisation {options['organization']!r}.")
        try:
            team = get_user_model().objects.get(username=options["user"])
        except get_user_model().DoesNotExist as error:
            raise CommandError(f"Kein Konto {options['user']!r}.") from error

        today = timezone.localdate()
        created = 0
        with transaction.atomic(), acting_as(team):
            for name, description, status, visible, milestones in DEMO:
                if Project.objects.filter(organization_id=organization["id"], name=name).exists():
                    continue
                created += 1
                project = Project.objects.create(
                    user=team, organization_id=organization["id"], name=name, description=description, status=status,
                    owner=team, portal_visible=visible, start_date=today - timedelta(days=20),
                    due_date=today + timedelta(days=30),
                )
                for position, (title, days, done, tasks) in enumerate(milestones):
                    milestone = Milestone.objects.create(user=team, project=project, title=title, position=position,
                                                         due_date=today + timedelta(days=days), done=done)
                    for index, (task, task_done) in enumerate(tasks):
                        Task.objects.create(user=team, project=project, milestone=milestone, title=task,
                                            done=task_done, position=index)

        self.stdout.write(self.style.SUCCESS(f"{created} Demo-Projekt(e) für {organization['name']} angelegt."))
