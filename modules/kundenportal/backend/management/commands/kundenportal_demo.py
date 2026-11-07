"""
Eine Demo des Kunden-Portals: `manage.py kundenportal_demo --user <team>`.

Legt die Demo-Organisationen des CRM an (`crm_demo`), an der „Bäckerei Sonnenschein“ den Zugang
`kunde-demo`, drei Anliegen mit Verlauf (`tickets_demo`) und - sind die Module da - ein Projekt im
Portal und ein internes (`projekte_demo`) sowie drei Rechnungen und einen Entwurf (`erpnext_demo`).
Dazu (Kunden-Portal 0.5) einen zweiten Zugang `it-demo` mit eingeschränkten Rechten: nur das erste
freigegebene Projekt, Rechnungen seiner Projekte, schreibend - und ein Anliegen in diesem Projekt.
`kunde-demo` ist Portal-Admin. Fehlt noch ein Ansprechpartner im Portal, wird die Vorgabe gesetzt
(`DEMO_CONTACT`, mit Beispielnummer - nie eine echte). Das Passwort steht am Ende in der Ausgabe - ein zweiter Lauf legt nichts
doppelt an und setzt es neu (`--password`).
Nur fuer Entwicklung und Vorfuehrung, nie auf einem Server mit echten Kunden.
"""

from django.contrib.auth import get_user_model
from django.core.management import call_command, get_commands
from django.core.management.base import BaseCommand, CommandError

from core.backend.platform.portal import create_portal_user, portal_account
from core.backend.platform.models import Company
from modules.crm.public import contact_by_email, organization_company

from ...access import ADMIN, Rights, access_of, project_choices, save_rights
from ...api import MODULE
from ...models import PortalAccess

#: Die Geschäftsführerin der Bäckerei aus `crm_demo`.
DEMO_EMAIL = "clara.weiss@example.org"
USERNAME = "kunde-demo"
#: Der zweite Zugang mit eingeschränkten Rechten (0.5).
IT_USERNAME = "it-demo"
IT_EMAIL = "it@baeckerei-sonnenschein.example.org"
IT_TICKET = "Kassendrucker druckt keine Belege"
#: Der Ansprechpartner im Portal (0.5) - eine Beispielnummer, keine echte.
DEMO_CONTACT = {"name": "Dustin Ludwig", "role": "Geschäftsführer", "phone": "+49 30 1234567",
                "whatsapp_text": "Hallo Herr Ludwig, ich habe eine Frage zum Kunden-Portal."}


class Command(BaseCommand):
    help = "Legt eine Demo für das Kunden-Portal an: Organisation, Zugang „kunde-demo“, drei Anliegen."

    def add_arguments(self, parser):
        parser.add_argument("--user", required=True, help="Benutzername aus dem Team, das antwortet")
        parser.add_argument("--password", default="Portal-Demo-2026", help="Passwort für „kunde-demo“")
        parser.add_argument("--auch-im-betrieb", action="store_true",
                            help="auch mit MODULSTACK_ENV=prod - dann ein Zugang mit bekanntem Passwort")

    def handle(self, *args, **options):
        from django.conf import settings

        # Ein Zugang mit bekanntem Passwort gehört nicht auf einen Server mit echten Kunden
        # (Sicherheits-Review 25.10.2026) - nur, wer es ausdrücklich will.
        if getattr(settings, "PRODUCTION", False) and not options["auch_im_betrieb"]:
            raise CommandError("Im Echtbetrieb (MODULSTACK_ENV=prod) keine Demo - sonst mit --auch-im-betrieb.")
        call_command("crm_demo", user=options["user"], stdout=self.stdout)
        owner = contact_by_email(DEMO_EMAIL)
        if owner is None:
            raise CommandError(f"Die Demo-Organisation mit {DEMO_EMAIL} fehlt - lief `crm_demo`?")
        organization_id = owner["organization_id"]
        # Die Zugaenge gehoeren dem Unternehmen der Organisation (Core 1.3.5, Stufe 4).
        company = Company.objects.get(pk=organization_company(organization_id))

        User = get_user_model()
        user = User.objects.filter(username=USERNAME).first()
        if user is None:
            user = create_portal_user(username=USERNAME, email=DEMO_EMAIL, password=options["password"],
                                      first_name="Clara", last_name="Weiß", module=MODULE, subject=organization_id,
                                      company=company)
        else:
            account = portal_account(user)
            if account is None or account.module != MODULE or account.subject != organization_id:
                raise CommandError(f"„{USERNAME}“ gibt es schon, aber nicht als Zugang der Demo-Organisation.")
            user.set_password(options["password"])
            user.is_active = True
            user.save()

        call_command("tickets_demo", organization=organization_id, user=options["user"], customer=USERNAME,
                     stdout=self.stdout)
        # Projekte sind kein Muss fuer das Portal - nur, wenn das Modul installiert ist.
        if "projekte_demo" in get_commands():
            call_command("projekte_demo", organization=organization_id, user=options["user"], stdout=self.stdout)
        # Rechnungen im Portal - nur, wenn die Buchhaltung installiert ist.
        if "erpnext_demo" in get_commands():
            call_command("erpnext_demo", organization=organization_id, stdout=self.stdout)
        save_rights(access_of(user.portal_account), ADMIN)
        self.it_demo(organization_id, options["password"], company)
        self.contact_demo(company)
        # Die Antworten fuer Kunden der KI im Portal (KI 0.3) - nur, wenn die Erweiterung da ist.
        if "kundenportal_ki_demo" in get_commands():
            call_command("kundenportal_ki_demo", stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS(
            f"Kunden-Portal: /kundenportal - angemeldet als „{USERNAME}“ (Portal-Admin) oder „{IT_USERNAME}“ "
            f"(nur ein Projekt) mit „{options['password']}“."
        ))

    def contact_demo(self, company) -> None:
        """Die Vorgabe „Ihr Ansprechpartner“ - nur, wenn noch keiner eingetragen ist; ein eigener bleibt."""
        from ...contact import apply, clean
        from ...models import PortalContact

        contact = PortalContact.load(company)
        if contact.name:
            return
        apply(contact, clean(DEMO_CONTACT), None)
        contact.active = True
        contact.save()

    def it_demo(self, organization_id: str, password: str, company) -> None:
        """`it-demo`: nur das erste freigegebene Projekt, Rechnungen seiner Projekte, schreibend - ohne Projekte keiner."""
        User = get_user_model()
        projects = [p for p in project_choices(organization_id, company.pk) if not p.get("support")]
        if not projects:
            return
        project = projects[0]
        user = User.objects.filter(username=IT_USERNAME).first()
        if user is None:
            user = create_portal_user(username=IT_USERNAME, email=IT_EMAIL, password=password, first_name="Ivo",
                                      last_name="Teichmann", module=MODULE, subject=organization_id, company=company)
        else:
            account = portal_account(user)
            if account is None or account.module != MODULE or account.subject != organization_id:
                raise CommandError(f"„{IT_USERNAME}“ gibt es schon, aber nicht als Zugang der Demo-Organisation.")
            user.set_password(password)
            user.is_active = True
            user.save()
        save_rights(access_of(user.portal_account), Rights(
            all_projects=False, project_ids=frozenset({str(project["id"])}), invoices=PortalAccess.PROJECTS,
            read_only=False, manage_accounts=False))
        self.it_ticket(user, organization_id, project, str(company.pk))

    def it_ticket(self, user, organization_id: str, project: dict, company_id: str) -> None:
        """Ein Anliegen im Projekt von `it-demo` - über denselben Weg wie im Portal (Projekt vorn in der Nummer)."""
        from django.db import transaction

        from core.backend.database.actor import acting_as
        from modules.tickets.public import create_customer_ticket, customer_tickets

        from ...events import customer_ticket_created, customer_ticket_parent

        if any(t["title"] == IT_TICKET for t in customer_tickets(organization_id, company_id)):
            return
        data = {"project_id": str(project["id"])}
        with transaction.atomic(), acting_as(user):
            answers = customer_ticket_parent.send(sender=None, organization_id=organization_id, data=data,
                                                  company_id=company_id)
            parent = next((str(answer) for _, answer in answers if answer), "")
            ticket = create_customer_ticket(organization_id, user, IT_TICKET,
                                            "Seit dem Update druckt der Kassendrucker in Filiale Nord keine Belege mehr.",
                                            parent=parent, company_id=company_id)
            customer_ticket_created.send(sender=None, organization_id=organization_id, ticket_id=ticket["id"], data=data,
                                         company_id=company_id)
