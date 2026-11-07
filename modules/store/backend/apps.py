from django.apps import AppConfig


class StoreConfig(AppConfig):
    """
    Der Store - Module, Erweiterungen und (mit libreworkspace) die Apps des
    Servers an einer Stelle finden und installieren.

    Die Module der WebSuite kommen mit ihrem Update; das Backend zeigt sie und laedt Community-Module
    aus hinterlegten Quellen (Katalog, Git-Repository, `sources.py`) und reicht deren Pakete an den
    Installer des Core. Die Apps des Servers bringt libreworkspace
    als eigene Store-Quelle im Frontend mit - der Store kennt das Modul nicht.
    """

    name = "modules.store.backend"
    label = "store"
    verbose_name = "Store"

    def ready(self):
        from core.backend.registry import register_router, register_schedule

        from . import updates
        from .api import router

        # Nur mit Sitzung (Core 1.3.9): installieren und Quellen hinterlegen sind heikel - kein
        # API-Schluessel erreicht den Store, eine Demo schreibt hier nichts (`demo_gate.py`).
        register_router("/store", router, module="store", session_only=True)
        # Updates der Module nacheinander, sobald der Installer frei ist (Einzel-Updates, Stufe 4).
        register_schedule("store.updates", label="store.updates.schedule", every=updates.interval,
                          job=updates.run_queue, module="store")
        # Nachts automatisch, nach dem Core (Einzel-Updates, Stufe 5).
        register_schedule("store.updates.nightly", label="store.updates.nightly", every=15,
                          job=updates.nightly, module="store")
