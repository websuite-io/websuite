"""
Die Demo-Skripte fuer ein Konto anlegen - das Telefonskript und das Videoskript.

    python core/backend/manage.py scripts_demo --user <name>

Ein zweiter Aufruf legt nichts doppelt an.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from modules.scripts.public import create_demo_phone_script, create_demo_video_script


class Command(BaseCommand):
    help = "Legt die Demo-Skripte für ein Konto an."

    def add_arguments(self, parser):
        parser.add_argument("--user", required=True, help="Benutzername des Kontos.")

    def handle(self, *args, **options):
        try:
            user = get_user_model().objects.get(username=options["user"])
        except get_user_model().DoesNotExist:
            raise CommandError(f"Kein Konto „{options['user']}“.")
        for script in (create_demo_phone_script(user), create_demo_video_script(user)):
            self.stdout.write(f"{script.title} ({script.sections.count()} Abschnitte)")
