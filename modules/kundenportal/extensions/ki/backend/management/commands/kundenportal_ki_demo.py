"""
Die Demo der KI im Portal: `manage.py kundenportal_ki_demo` - ruft `kundenportal_demo` von selbst,
wenn die Erweiterung da ist. Setzt den Text „Antworten für Kunden“ des ersten Unternehmens, solange er leer ist; ein eigener
bleibt. Nur fuer Entwicklung und Vorfuehrung.
"""

from django.core.management.base import BaseCommand

from ...models import PortalKiSettings, PortalKnowledge

DEMO_KNOWLEDGE = """Öffnungszeiten des Supports: Montag bis Freitag 8–17 Uhr. Außerhalb dieser Zeiten antworten wir am nächsten Werktag.
Störungen melden Sie am schnellsten als neues Anliegen im Portal; dringende Störungen zusätzlich telefonisch beim Ansprechpartner.
Reaktionszeit: Wir melden uns innerhalb eines Werktags; bei Störungen mit Ausfall innerhalb von vier Stunden während der Öffnungszeiten.
Rechnungen: Zahlbar innerhalb von 14 Tagen nach Rechnungsdatum; Fragen zu einer Rechnung bitte mit der Rechnungsnummer als Anliegen stellen.
Kündigung: Laufende Leistungen sind mit der vereinbarten Frist zum Laufzeitende kündbar - die Frist steht bei der Leistung.
Zugänge: Weitere Zugänge zum Portal legt Ihr Portal-Admin unter „Zugänge“ an; ein vergessenes Passwort setzen Sie über „Passwort vergessen“ zurück."""


class Command(BaseCommand):
    help = "Setzt die Demo-„Antworten für Kunden“ der KI im Portal, solange der Text leer ist."

    def handle(self, *args, **options):
        from core.backend.database.companies import first_company

        company = first_company()
        settings = PortalKiSettings.load()
        if PortalKnowledge.text_of(company.pk).strip():
            self.stdout.write("KI im Portal: „Antworten für Kunden“ ist schon gefüllt - bleibt.")
            return
        PortalKnowledge.objects.update_or_create(company=company, defaults={"knowledge": DEMO_KNOWLEDGE})
        settings.ask_enabled = True
        settings.save()
        self.stdout.write(self.style.SUCCESS("KI im Portal: Demo-„Antworten für Kunden“ gesetzt."))
