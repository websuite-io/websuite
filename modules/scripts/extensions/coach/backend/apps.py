from django.apps import AppConfig


class ScriptsCoachConfig(AppConfig):
    """
    KI-Coach (Skript 1.0) - eine Erweiterung von „Skript üben“ mit `depends_on: ["ki"]`: nach einem
    gesprochenen Durchgang eine Rückmeldung der KI aus dem Wortvergleich (`api.py`). Das Modul kennt
    die KI nicht; es bietet nur den Platz `scripts.run.feedback` an. Ohne KI wird die Erweiterung nicht
    geladen, abgeschaltet gibt es weder Knopf noch Endpunkt. Keine Tabellen - gezählt wird für die
    Bremse im Zwischenspeicher.
    """

    name = "modules.scripts.extensions.coach.backend"
    label = "scripts_coach"
    verbose_name = "Skript üben: KI-Coach"

    def ready(self):
        from core.backend.registry import register_router

        from .api import router

        # Jede Rückmeldung geht an einen fremden Dienst: nur mit Sitzung, nie mit einem Schlüssel.
        register_router("/scripts-coach", router, module="scripts.coach", session_only=True)
