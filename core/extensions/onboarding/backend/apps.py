from django.apps import AppConfig


class OnboardingConfig(AppConfig):
    """
    Onboarding je Modul - eine Erweiterung des Core (`core.onboarding`, docs/roadmap/v1-3-8/onboarding.md):
    Checklisten der ersten Schritte, Fortschritt je Benutzer, neu starten in den Einstellungen.

    Den Uebungsmodus selbst baut der Core (`platform/practice.py`), damit er fuer jedes Modul gleich prueft.
    Diese Erweiterung merkt sich nur, was erledigt oder geuebt ist (`practice.set_recorder`). Aus heisst aus:
    die Endpunkte antworten mit 404, `record` merkt sich nichts, die Checkliste fehlt.
    """

    name = "core.extensions.onboarding.backend"
    label = "core_onboarding"
    verbose_name = "Core: Onboarding"

    def ready(self):
        from core.backend.platform import practice
        from core.backend.registry import register_backup, register_router

        from . import onboarding_api
        from .backup_io import OnboardingBackup

        register_router("/onboarding", onboarding_api.router, module=onboarding_api.MODULE, session_only=True)
        # Der eigene Fortschritt gehoert in die Sicherung des Kontos.
        register_backup(OnboardingBackup(), module=onboarding_api.MODULE)
        practice.set_recorder(onboarding_api.record)
