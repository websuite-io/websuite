from django.apps import AppConfig


class TicketsMailConfig(AppConfig):
    """
    Tickets per Mail (`tickets.mail`) - eine Erweiterung der Tickets, die das Modul Mail braucht.

    - `mail_received` (aus `modules.mail.public`): eine Mail an ein Postfach fuer Tickets wird ein
      Ticket - oder ein Eintrag im Verlauf, wenn sie zu einem gehoert (Unterhaltung oder Nummer im
      Betreff).
    - `ticket_event_created` (aus `modules.tickets.public`): eine Antwort an den Kunden geht als Mail
      in derselben Unterhaltung hinaus; der Zeitplan `tickets.mail.send` wiederholt Fehlschlaege.
    - Das Ziel `tickets.ticket` fuer Mail (Anzeige und „Zuordnen“).

    Alles traegt die Kennung `tickets.mail` - ist sie aus (oder Mail), ruht alles.
    """

    name = "modules.tickets.extensions.mail.backend"
    label = "tickets_mail"
    verbose_name = "Tickets: per Mail"

    def ready(self):
        from core.backend.registry import connect_receiver, register_router, register_schedule
        from modules.mail.public import mail_received, register_link_target
        from modules.tickets.public import ticket_event_created, ticket_merge_check, ticket_merged

        from . import inbound, outbound
        from .api import router

        module = "tickets.mail"
        register_router("/tickets/mail", router, module=module, session_only=True)
        connect_receiver(mail_received, inbound.on_received, module=module, dispatch_uid="tickets_mail_received")
        connect_receiver(ticket_event_created, outbound.on_event, module=module, dispatch_uid="tickets_mail_event")
        # Zusammenfuehren (Ticket 0.6): Mails und Empfaenger ziehen mit.
        connect_receiver(ticket_merged, inbound.on_merged, module=module, dispatch_uid="tickets_mail_merged")
        connect_receiver(ticket_merge_check, inbound.merge_check, module=module, dispatch_uid="tickets_mail_merge_check")
        register_schedule("tickets.mail.send", label="tickets.mail.schedule", every=outbound.interval,
                          job=outbound.retry, module=module)
        register_link_target("tickets.ticket", label="tickets.mail.target", module=module,
                             search=inbound.search, describe=inbound.describe, allowed=inbound.allowed,
                             visible=inbound.visible)
