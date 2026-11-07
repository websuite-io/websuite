"""
`manage.py zweiter_faktor_zuruecksetzen <benutzername>` - den zweiten Faktor eines Kontos entfernen
(Core 1.3.8), etwa wenn ein lokales Konto des Teams Gerät und Wiederherstellungscodes verloren hat.
Alle Sitzungen des Kontos enden, seine Schlüssel und OAuth-Tokens gelten nicht mehr. Portal-Zugänge setzt das Team im CRM an der Organisation zurück.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Den zweiten Faktor eines Kontos zurücksetzen."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        from core.backend.accounts.two_factor_api import reset_by_team

        user = get_user_model().objects.filter(username=options["username"]).first()
        if user is None:
            raise CommandError("Dieses Konto gibt es nicht.")
        if reset_by_team(user, actor=None):
            self.stdout.write("Zweiter Faktor entfernt, Sitzungen beendet, Schlüssel widerrufen.")
        else:
            self.stdout.write("Dieses Konto hatte keinen zweiten Faktor.")
