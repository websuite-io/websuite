from django.apps import AppConfig


class CrmKiConfig(AppConfig):
    """
    KI-Vorschläge im CRM - eine Erweiterung des CRM mit `depends_on: ["ki"]`: sie meldet bei der KI
    den Kontext `crm.organization` an (über `modules/ki/public`) und füllt im Browser den Platz
    `crm.email.assist` am Reiter „E-Mail“ der Chronik. Das CRM selbst kennt die KI nicht; ohne KI wird
    die Erweiterung nicht geladen, abgeschaltet gibt es weder Kontext noch Knopf. Keine Tabellen.
    """

    name = "modules.crm.extensions.ki.backend"
    label = "crm_ki"
    verbose_name = "CRM: KI"

    def ready(self):
        from modules.ki.public import register_context

        from .context import FIELDS, KIND, MODULE, build

        register_context(KIND, build, module=MODULE, fields=FIELDS)
