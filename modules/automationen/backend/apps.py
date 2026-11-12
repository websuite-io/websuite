from django.apps import AppConfig


class AutomationenConfig(AppConfig):
    """
    Automationen - fertige Vorlagen fuer die Module, ausgefuehrt und bearbeitet in n8n.

    Das Modul kennt kein Programm: die Erweiterungen melden sie an (`public/register_provider`).
    Die Ereignisse kommen vom Core (`platform/events.py`), das Modul legt je Vorlage das
    Abonnement an.
    """

    name = "modules.automationen.backend"
    label = "automationen"
    verbose_name = "Automationen"

    def ready(self):
        from core.backend.registry import register_event_handler, register_router, register_schedule

        from . import rules
        from .api import router
        from .rules_api import router as rules_router

        register_router("/automationen", router, module="automationen")
        # Eigene Regeln: Ereignisse vom Core einreihen, im Zeitplan ausfuehren (`rules.py`).
        register_router("/automationen/rules", rules_router, module="automationen")
        register_event_handler(rules.on_event, module="automationen")
        # Fertige Laeufe der Regeln gehen nach 90 Tagen (Core 1.3.8, Aufbewahrungsfristen); wartende bleiben.
        from core.backend.registry import register_retention

        from .models import RuleRun

        register_retention("automationen.runs", model=RuleRun, field="finished_at", days=90,
                           label="automationen.retention.runs", module="automationen")
        register_schedule("automationen.rules", label="automationen.rules.schedule.label", every=rules.interval,
                          job=rules.run, module="automationen")

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("automationen", create=demo.create, label="demo.data.automationen", order=80)
