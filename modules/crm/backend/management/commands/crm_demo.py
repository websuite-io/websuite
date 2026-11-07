"""
Demo-Daten fuer das CRM: `manage.py crm_demo --user <name>`.

Legt drei Organisationen in verschiedenen Status mit Kontakten und
einigen Chronik-Eintraegen an - genug, um Liste, Detailansicht und Chronik
durchzugehen. Ein zweiter Lauf legt nichts doppelt an. Das Telefonskript fuer die
Anrufansicht legt seit CRM 0.8 das Modul Skript selbst an (`scripts_demo`) - das CRM
haengt nicht mehr von ihm ab.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.backend.database.actor import acting_as

from ...models import Activity, Contact, Organization

DEMO = [
    {
        "org": dict(name="Bäckerei Sonnenschein GmbH", kind="Firma", street="Hauptstraße 12",
                    postal_code="10115", city="Berlin", country="Deutschland",
                    website="https://example.org/sonnenschein", email="info@example.org",
                    phone_area="30", phone_number="1234567"),
        "contacts": [
            dict(first_name="Clara", last_name="Weiß", role="Geschäftsführerin",
                 email="clara.weiss@example.org", phone_area="30", phone_number="1234567",
                 phone_extension="12"),
            dict(first_name="Jonas", last_name="Krüger", role="Einkauf",
                 email="jonas.krueger@example.org", phone_area="151", phone_number="23456789"),
        ],
        "status": "quali_call", "calls": [0, 1],
    },
    {
        "org": dict(name="Sportverein Grün-Weiß e.V.", kind="Verein", street="Am Sportplatz 3",
                    postal_code="50667", city="Köln", country="Deutschland",
                    phone_area="221", phone_number="987654"),
        "contacts": [
            dict(first_name="Mehmet", last_name="Yılmaz", role="Vorstand",
                 email="vorstand@example.net", phone_area="221", phone_number="987654"),
        ],
        "status": "closing_call", "calls": [0],
    },
    {
        "org": dict(name="Müller & Söhne Elektro", kind="Firma", street="Industrieweg 7",
                    postal_code="80331", city="München", country="Deutschland",
                    phone_area="89", phone_number="5551234"),
        "contacts": [
            dict(first_name="Anna", last_name="Müller", role="Prokuristin",
                 email="anna.mueller@example.com", phone_area="89", phone_number="5551234",
                 phone_extension="3"),
            dict(first_name="Peter", last_name="Müller", role="Inhaber",
                 email="peter.mueller@example.com", phone_area="170", phone_number="7654321"),
        ],
        "status": "kunde", "calls": [1, 0],
    },
]


class Command(BaseCommand):
    help = "Legt Demo-Daten für das CRM an (Organisationen, Kontakte, Chronik)."

    def add_arguments(self, parser):
        parser.add_argument("--user", required=True, help="Benutzername, der als Ersteller eingetragen wird")

    def handle(self, *args, **options):
        try:
            user = get_user_model().objects.get(username=options["user"])
        except get_user_model().DoesNotExist:
            raise CommandError(f"Kein Konto {options['user']!r}.")

        with transaction.atomic(), acting_as(user):
            created = 0
            for entry in DEMO:
                if Organization.objects.filter(name=entry["org"]["name"]).exists():
                    continue
                created += 1
                org = Organization.objects.create(user=user, source="Demo", assigned_to=user, **entry["org"])
                contacts = [Contact.objects.create(user=user, organization=org, **c) for c in entry["contacts"]]
                Organization.objects.filter(pk=org.pk).update(contact=contacts[0])
                org.refresh_from_db()
                # Mit `save`: der Statuswechsel steht in der Chronik.
                org.status = entry["status"]
                org.save()
                for contact_index in entry["calls"]:
                    Activity.objects.create(
                        user=user, organization=org, contact=contacts[contact_index],
                        kind=Activity.CALL, reached=True, appointment=entry["status"].startswith("closing"),
                        duration_seconds=180,
                        occurred_at=timezone.now() - timedelta(days=3), summary="Erstanruf",
                        notes="Demo-Gespräch.",
                    )
                Activity.objects.create(
                    user=user, organization=org, kind=Activity.NOTE, summary="Notiz",
                    notes="Bevorzugt Anrufe vormittags.",
                )

        self.stdout.write(self.style.SUCCESS(
            f"{created} Organisation(en) angelegt für {user.get_username()}."
        ))
