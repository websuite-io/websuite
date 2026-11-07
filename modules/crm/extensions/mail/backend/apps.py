from django.apps import AppConfig


class CrmMailConfig(AppConfig):
    """
    Mails im CRM (`crm.mail`) - eine Erweiterung des CRM, die das Modul Mail braucht (`depends_on`).

    - Hoert auf `mail_received` (aus `modules.mail.public`) und haengt eine neue Mail an die
      Organisation ihres Absenders (`assign.py`).
    - Bietet Mail das Ziel `crm.organization` an - fuer „Zuordnen“ von Hand in der App Mail.
    - `/api/crm/mail`: die Mails einer Organisation fuer die Karte an ihrer Seite - nur mit Sitzung,
      nie mit einem API-Schluessel (wie `/api/mail`).

    Alles traegt die Kennung `crm.mail`: ist sie aus (oder Mail), ruhen Empfaenger, Ziel und Router.
    """

    name = "modules.crm.extensions.mail.backend"
    label = "crm_mail"
    verbose_name = "CRM: Mails"

    def ready(self):
        from core.backend.registry import connect_receiver, register_demo_data, register_router
        from modules.mail.public import mail_received, register_link_target

        from . import assign, demo
        from .api import router

        module = "crm.mail"
        register_router("/crm/mail", router, module=module, session_only=True)
        connect_receiver(mail_received, assign.on_received, module=module, dispatch_uid="crm_mail_received")
        register_link_target("crm.organization", label="crm.mail.target.organization", module=module,
                             search=assign.search, describe=assign.describe, allowed=assign.allowed,
                             visible=assign.visible)
        register_demo_data(module, create=demo.create, clear=demo.clear, label="crm.mail.demo", order=46,
                           after=("crm", "mail"))
