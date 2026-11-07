"""
Demo-Daten des Kunden-Portals (Core 1.3.7) - ein Portal-Zugang je Unternehmen der Demo, mit dem
bekannten Passwort der Demo (`context.passwords["portal"]`).

Im ersten Unternehmen laeuft der vorhandene Befehl `kundenportal_demo` (Zugaenge `kunde-demo` als
Portal-Admin und `it-demo` mit einem Projekt, drei Anliegen mit Verlauf, Projekte, Rechnungen, der
Ansprechpartner und - ist die Erweiterung da - die Antworten der KI fuer Kunden). Im zweiten bekommt
der erste Kunde aus dem CRM den Zugang `kunde-nord` als Portal-Admin.
"""

from __future__ import annotations

from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command

from core.backend.i18n import tr_later
from core.backend.platform.portal import create_portal_user, portal_account
from core.backend.platform.models import PortalAccount

from .access import ADMIN, access_of, save_rights
from .api import MODULE
from .management.commands.kundenportal_demo import IT_USERNAME, USERNAME

SECOND_USERNAME = "kunde-nord"


def create(context) -> dict:
    password = context.passwords.get("portal") or ""
    call_command("kundenportal_demo", user=context.team.get_username(), password=password, auch_im_betrieb=True,
                 stdout=StringIO())
    accounts = [{"username": USERNAME, "company_id": str(context.companies[0].pk)},
                {"username": IT_USERNAME, "company_id": str(context.companies[0].pk)}]
    if len(context.companies) > 1:
        second = str(context.companies[1].pk)
        org = next((o for o in context.results.get("crm", {}).get("organizations", [])
                    if o["status"] == "kunde" and o["company_id"] == second), None)
        if org is not None:
            user = create_portal_user(username=SECOND_USERNAME, email=f"{SECOND_USERNAME}@example.com",
                                      password=password, first_name="Nora", last_name="Lange", module=MODULE,
                                      subject=org["id"], company=context.companies[1])
            save_rights(access_of(portal_account(user)), ADMIN)
            accounts.append({"username": SECOND_USERNAME, "company_id": second, "organization": org["name"]})
    if getattr(context, "scale", 1) > 1:
        bulk(context)
    return {"summary": tr_later("{count} Portal-Zugänge", count=len(accounts)), "accounts": accounts}


#: Leistungstest (Kunden-Portal 0.6, Plan für 1.0): so viele Anliegen bekommt die Organisation von
#: `kunde-demo` dazu - eine Organisation mit 5 000 Anliegen soll flüssig blättern.
BULK_TICKETS = 5000
BATCH = 1000


def bulk(context) -> int:
    """5 000 Anliegen mit Verlauf an der Organisation von `kunde-demo` - mit `bulk_create`, nur im Leistungstest."""
    from datetime import timedelta

    from django.db.models import Max

    from modules.tickets.public import Ticket, TicketEvent

    account = PortalAccount.objects.filter(module=MODULE, user__username=USERNAME).first()
    if account is None:
        return 0
    rng = context.random("kundenportal.bulk")
    now = context.now
    start = (Ticket.objects.filter(parent="").aggregate(m=Max("number"))["m"] or 0) + 1
    titles = ("Drucker druckt nicht", "VPN bricht ab", "Neues Konto für Mitarbeiterin", "Rechnung unklar",
              "Webseite langsam", "Mail kommt nicht an", "Lizenz verlängern", "Backup prüfen")
    statuses = [status for status, _ in Ticket.STATUSES]
    for offset in range(0, BULK_TICKETS, BATCH):
        tickets = []
        for index in range(offset, min(BULK_TICKETS, offset + BATCH)):
            created = now - timedelta(days=rng.randint(0, 720), hours=rng.randint(0, 23))
            status = rng.choice(statuses)
            tickets.append(Ticket(
                user=account.user, organization_id=account.subject, company_id=account.company_id,
                title=f"{titles[index % len(titles)]} ({index + 1})", description="Masse für den Leistungstest.",
                status=status, number=start + index, parent="", display_id=f"T{start + index}",
                closed_at=created + timedelta(days=2) if status == Ticket.DONE else None))
        Ticket.objects.bulk_create(tickets)
        events = []
        for ticket in tickets:
            events.append(TicketEvent(ticket=ticket, user=account.user, kind=TicketEvent.CREATED, from_customer=True))
            events.append(TicketEvent(ticket=ticket, user=context.team, kind=TicketEvent.COMMENT, public=True,
                                      body="Danke - wir kümmern uns."))
        TicketEvent.objects.bulk_create(events)
    return BULK_TICKETS


def clear(context) -> None:
    """Die Portal-Konten dieses Moduls (mit ihren Zugaengen) und alle Zeilen des Moduls."""
    from core.backend.platform.demo import clear_module

    ids = PortalAccount.objects.filter(module=MODULE).values_list("user_id", flat=True)
    get_user_model().objects.filter(pk__in=list(ids), is_staff=False).delete()
    clear_module("kundenportal")
