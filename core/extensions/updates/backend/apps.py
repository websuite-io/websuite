from django.apps import AppConfig


class UpdatesConfig(AppConfig):
    """
    Updates aus der App - eine Erweiterung des Core (`core.updates`,
    docs/roadmap/v1-3-2/core-und-websuite.md): Einstellungen → Über → Updates, Kanal, Auftrag an
    `modulstack-update`, und stuendlich, ob das naechtliche Core-Update auf Module wartet (`hold`).

    Den gemeinsamen Stand (`update.json`, Kanal je Modul, installierte Version) haelt der Core
    (`platform/update_state.py`) - der Store braucht ihn auch ohne diese Erweiterung. Nur mit
    Sitzung, nie mit Schluessel (`session_only`). Aus heisst aus: die Endpunkte antworten mit 404,
    der Abschnitt fehlt, der Zeitplan ruht.
    """

    name = "core.extensions.updates.backend"
    label = "core_updates"
    verbose_name = "Core: Updates aus der App"

    def ready(self):
        from core.backend.registry import register_router, register_schedule

        from . import updates_api

        module = "core.updates"
        register_router("/updates", updates_api.router, module=module, session_only=True)
        # Wartet das naechtliche Core-Update auf Module? Stuendlich, damit es auch ohne geoeffnete
        # Seite stimmt (Einzel-Updates, Stufe 5).
        register_schedule("core.updates.hold", label="core.updates.hold.schedule", every=updates_api.hold_interval,
                          job=updates_api.check_hold, module=module)
