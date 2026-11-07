from django.apps import AppConfig


class MailConfig(AppConfig):
    """
    Mail - Postfaecher abholen, Unterhaltungen lesen, aus dem Postfach antworten (Mail 0.1).

    Meldet an: die Verbindungsart `mail` (Einstellungen → Verbindungen), den Router `/api/mail`
    (nur mit Sitzung), den Zeitplan `mail.fetch`, die Rechte `mail.read` und `mail.send` und die
    Demo-Daten. Mail kennt kein CRM und keine Tickets - deren Erweiterungen (`crm.mail`,
    `tickets.mail`) haengen sich an `public/`.
    """

    name = "modules.mail.backend"
    label = "mail"
    verbose_name = "Mail"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            register_connection_kind,
            register_demo_data,
            register_right,
            register_router,
            register_schedule,
            register_search,
        )

        from . import demo, files, net, store  # noqa: F401 - files: Aufraeumen der Anhaenge
        from .api import router
        from .models import Mailbox, MailSettings
        from .search import search

        module = "mail"
        register_router("/mail", router, module=module, session_only=True)
        register_right("mail.read", module=module)
        register_right("mail.send", module=module)
        # Suche in der Kopfzeile (Mail 0.2): Unterhaltungen nach Betreff und Absender, nur mit `mail.read` und Sitzung.
        register_search(module, search, session_only=True)

        def in_use(connection) -> list[str]:
            return ["mail.connection.usedBy"] if Mailbox.objects.filter(connection_id=str(connection.id)).exists() else []

        register_connection_kind(
            ConnectionKind(kind=net.KIND, label="mail.connection.kind", fields=net.FIELDS, test=net.test_connection,
                           in_use=in_use, clean=net.clean),
            module=module,
        )

        def interval() -> int:
            try:
                if not Mailbox.objects.filter(active=True).exists():
                    return 0
                return MailSettings.current().interval_minutes
            except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
                return 0

        register_schedule("mail.fetch", label="mail.schedule.fetch", every=interval, job=store.run, module=module)
        register_demo_data(module, create=demo.create, label="mail.demo.data", order=45, after=("crm", "tickets"))

        # Leistungstest (Core 1.3.8): 20 000 Mails im Postfach der Demo (`demo.bulk`).
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check(module, check["name"], **{k: v for k, v in check.items() if k != "name"})
