"""
Demo-Daten fuer die Tickets: `manage.py tickets_demo --organization <id> --user <team> --customer <portal>`.

Drei Anliegen einer Organisation mit Verlauf - eines in Arbeit (mit interner Notiz, die der
Kunde nicht sieht), eines, das auf den Kunden wartet, eines erledigt. Geschrieben hat sie der
Kunde (`--customer`, ein Portal-Konto), geantwortet das Team (`--user`) - so sieht man beide
Seiten. Ein zweiter Lauf legt nichts doppelt an (Betreff je Organisation).
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.backend.database.actor import acting_as
from modules.crm.public import organization_summary

from ...api import add_comment
from ...models import Ticket

#: Betreff, Beschreibung, Priorität, Verlauf als (wer, Text, oeffentlich), Status am Ende.
DEMO = [
    ("Kasse in Filiale Mitte startet nicht",
     "Seit heute Morgen bleibt die Kasse beim Start im Ladebildschirm hängen. Neustart hat nichts geändert.",
     "high",
     [("team", "Danke für die Meldung – wir schauen uns das heute Vormittag per Fernwartung an.", True),
      ("team", "Fernwartung 10:30 mit Clara abgestimmt, Updatestand prüfen.", False),
      ("kunde", "Super, ab 10:30 ist jemand an der Kasse.", True)],
     Ticket.IN_PROGRESS),
    ("Zugang für neue Mitarbeiterin",
     "Ab dem 1. bekommen wir Verstärkung im Verkauf. Bitte einen Zugang zum Kassensystem anlegen.",
     "normal",
     [("team", "Gern. Schicken Sie uns bitte noch Vor- und Nachname und die E-Mail-Adresse der Kollegin.", True)],
     Ticket.WAITING),
    ("Schulungstermin bestätigen",
     "Können wir die Schulung für das Verkaufsteam auf Dienstag, 14 Uhr legen?",
     "low",
     [("team", "Dienstag 14 Uhr ist eingetragen, wir kommen zu zweit.", True),
      ("kunde", "Danke, die Schulung war prima!", True)],
     Ticket.DONE),
]


class Command(BaseCommand):
    help = "Legt Demo-Tickets einer Organisation an (Verlauf mit Kunde und Team)."

    def add_arguments(self, parser):
        parser.add_argument("--organization", required=True, help="Kennung der Organisation im CRM")
        parser.add_argument("--user", required=True, help="Benutzername aus dem Team, das antwortet")
        parser.add_argument("--customer", required=True, help="Benutzername des Portal-Kontos, das schreibt")

    def handle(self, *args, **options):
        User = get_user_model()
        organization = organization_summary(options["organization"])
        if organization is None:
            raise CommandError(f"Keine Organisation {options['organization']!r}.")
        try:
            team = User.objects.get(username=options["user"])
            customer = User.objects.get(username=options["customer"])
        except User.DoesNotExist as error:
            raise CommandError("Konto nicht gefunden - `--user` und `--customer` nennen bestehende Konten.") from error

        created = 0
        with transaction.atomic():
            for title, description, priority, history, status in DEMO:
                if Ticket.objects.filter(organization_id=organization["id"], title=title).exists():
                    continue
                created += 1
                with acting_as(customer):
                    ticket = Ticket.objects.create(user=customer, organization_id=organization["id"], title=title,
                                                   description=description, priority=priority)
                with acting_as(team):
                    ticket.assigned_to = team
                    ticket.save()
                for who, text, public in history:
                    author = team if who == "team" else customer
                    with acting_as(author):
                        add_comment(ticket, author, text, public=public)
                with acting_as(team):
                    ticket.status = status
                    ticket.save()

        self.stdout.write(self.style.SUCCESS(f"{created} Demo-Ticket(s) für {organization['name']} angelegt."))
