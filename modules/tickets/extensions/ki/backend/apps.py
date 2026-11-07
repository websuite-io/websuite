from django.apps import AppConfig


class TicketsKiConfig(AppConfig):
    """
    KI-Vorschläge für Tickets - eine Erweiterung der Tickets mit `depends_on: ["ki"]`: sie meldet bei
    der KI den Kontext `tickets.ticket` an (über `modules/ki/public`) und füllt im Browser den Platz
    `tickets.reply.assist` am Antwortfeld. Die Tickets selbst kennen die KI nicht; ohne KI wird die
    Erweiterung nicht geladen, abgeschaltet gibt es weder Kontext noch Knopf.

    Dazu (KI 0.3) Antwortvorschlaege mit Freigabe: bei einem neuen Anliegen eines Kunden entsteht -
    wenn eingeschaltet - ein Entwurf der KI am Ticket (`drafts.py`), geschrieben von der Aufgabe
    `tickets.ki.drafts`, sichtbar nur fuer das Team (Platz `tickets.reply.draft`, Router
    `/api/tickets-ki`). Nichts geht ohne das Team an den Kunden. Zwei eigene Tabellen: die
    Einstellung und die Entwuerfe.
    """

    name = "modules.tickets.extensions.ki.backend"
    label = "tickets_ki"
    verbose_name = "Tickets: KI"

    def ready(self):
        from core.backend.registry import connect_receiver, register_router, register_schedule
        from modules.ki.public import Option, register_context
        from modules.tickets.public import ticket_event_created

        from .api import router
        from .context import FIELDS, KIND, MODULE, build
        from .drafts import generate_pending, on_ticket_event

        register_context(KIND, build, module=MODULE, fields=FIELDS,
                         options=(Option("internal", label=internal_label, hint=internal_hint),))
        # Entwuerfe (KI 0.3): nur mit Sitzung - wie alles, was die KI betrifft.
        register_router("/tickets-ki", router, module=MODULE, session_only=True)
        connect_receiver(ticket_event_created, on_ticket_event, module=MODULE, dispatch_uid="tickets.ki.drafts")
        register_schedule("tickets.ki.drafts", label="tickets.ki.schedule.drafts", every=1, job=generate_pending,
                          module=MODULE)


def internal_label() -> str:
    from core.backend.i18n import tr

    return tr("Interne Notizen mitsenden")


def internal_hint() -> str:
    from core.backend.i18n import tr

    return tr("Sonst gehen nur die Beschreibung und die Antworten an den Kunden und von ihm an die KI.")
