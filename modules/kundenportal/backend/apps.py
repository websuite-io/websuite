from django.apps import AppConfig


class KundenportalConfig(AppConfig):
    """
    Das Kunden-Portal - Kunden sehen und eröffnen die Tickets ihrer Organisation.

    Zwei Router:

    - `/api/kundenportal` für das Team (nur Admins): Zugänge einer Organisation anlegen,
      sperren, löschen, neues Passwort.
    - `/api/portal` für Kunden (`portal=True`): das Einzige, was ein Portal-Konto ausser
      der Anmeldung erreicht (`core/backend/platform/portal_gate.py`).

    - `/api/kundenportal/register` (0.5, Stufe 2) ohne Anmeldung: einen Einladungslink prüfen und einlösen
      (`invitations.py`).
    - `/api/kundenportal/contact` (0.5): der Ansprechpartner im Portal - Vorgabe (Admins) und je
      Organisation (Schreibrecht im CRM); `/api/portal/contact` liefert ihn dem Kunden (`contact.py`).
    - `/api/portal/accounts` (0.5) für Portal-Admins und Zugänge mit „Zugänge verwalten“: die
      Zugänge der eigenen Organisation (`accounts.py`), nur mit Sitzung.

    Ein Zugang ist ein Portal-Konto des Core; was er im Portal darf, steht in der einzigen Tabelle
    des Moduls (`PortalAccess`, `access.py`). Die Tickets kommen über `modules/tickets/public/`, die
    Organisation über `modules/crm/public/`.
    """

    name = "modules.kundenportal.backend"
    label = "kundenportal"
    verbose_name = "Kunden-Portal"

    def ready(self):
        from core.backend.registry import connect_receiver, register_router

        from .accounts import accounts_router
        from .api import portal_router, team_router

        # Nur mit Sitzung: hier entstehen Anmeldelinks und Passwörter (Sicherheits-Review 25.10.2026).
        register_router("/kundenportal", team_router, module="kundenportal", session_only=True)

        # Mails bei Antworten und neuen Anliegen (0.2) - die Tickets melden, das Portal schickt.
        from modules.tickets.public import ticket_event_created

        from .notify import on_ticket_event

        connect_receiver(ticket_event_created, on_ticket_event, module="kundenportal", dispatch_uid="kundenportal.notify")
        # Zusammenfuehren im CRM (0.8): Zugaenge, Einladungen, Ansprechpartner haengen an der Kennung als Text.
        from modules.crm.public import organization_merge_check, organization_merged

        from . import merging

        connect_receiver(organization_merge_check, merging.check, module="kundenportal",
                         dispatch_uid="kundenportal.merge_check")
        connect_receiver(organization_merged, merging.merged, module="kundenportal", dispatch_uid="kundenportal.merged")
        register_router("/portal", portal_router, module="kundenportal", portal=True)
        # Zugänge verwalten (0.5) - für Portal-Admins; nur mit Sitzung, wie die Verwaltung des Teams.
        register_router("/portal/accounts", accounts_router, module="kundenportal", portal=True, session_only=True)
        # Das eigene Konto (0.6): Benachrichtigungen, Aktivität, E-Mail ändern - nur mit Sitzung (`profile.py`).
        from .profile import router as profile_router

        register_router("/portal/profile", profile_router, module="kundenportal", portal=True, session_only=True)
        # Aktivität des Kontos (0.6): jede Anmeldung eines Zugangs - aus heißt aus.
        from django.contrib.auth.signals import user_logged_in

        from .activity import on_logged_in

        connect_receiver(user_logged_in, on_logged_in, module="kundenportal", dispatch_uid="kundenportal.logins")
        # Einladungslinks (0.5, Stufe 2): Prüfen und Einlösen ohne Anmeldung - nur diese zwei Endpunkte,
        # mit CSRF (die Tür) und Bremse (`invitations.py`), im Sicherheitsvertrag unter ANONYMOUS. Auch für ein
        # angemeldetes Portal-Konto erreichbar (`portal=True`): wer einen Link öffnet, ist vielleicht schon angemeldet.
        from .invitations import register_router as invitation_router

        register_router("/kundenportal/register", invitation_router, module="kundenportal", public=True, portal=True)

        # Der Ansprechpartner im Portal (0.5, `contact.py`): eingestellt vom Team (nur Sitzung), gelesen im Portal.
        from core.backend.registry import register_backup, register_tables

        from . import contact
        from .backup_io import KundenportalBackup
        from .tables import TABLES

        register_router("/kundenportal/contact", contact.team_router, module="kundenportal", session_only=True)
        register_router("/portal/contact", contact.portal_router, module="kundenportal", portal=True)
        register_tables(TABLES, module="kundenportal")
        register_backup(KundenportalBackup(), module="kundenportal")

        # Die Spalte „Portal“ in der Liste der Organisationen: abgelaufene Einladungen fallen ohne Zutun heraus.
        from core.backend.registry import register_schedule

        from .state import sync_all

        register_schedule("kundenportal.portal_state", label="kundenportal.schedule.portalState", every=60, job=sync_all,
                          module="kundenportal")

        # Leistungstest (Core 1.3.8, Kunden-Portal 0.6): aus Sicht eines Zugangs mit 5 000 Anliegen.
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS, _customer

        for check in CHECKS:
            register_load_check("kundenportal", check["name"], user=_customer,
                                **{k: v for k, v in check.items() if k != "name"})

        # Suche über alle Module (Kunden-Portal 1.0): Zugänge für Administratoren - nur aus der Sitzung, wie
        # `/api/kundenportal`.
        from core.backend.registry import register_search

        from .search import search

        register_search("kundenportal", search, session_only=True)

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("kundenportal", create=demo.create, clear=demo.clear, label="demo.data.kundenportal",
                           order=90, after=("crm", "tickets", "projekte", "leistungen", "scripts"))
