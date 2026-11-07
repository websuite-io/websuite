from django.apps import AppConfig


class DemoConfig(AppConfig):
    """
    Demo - eine zweite Instanz zum Vorfuehren (Core 1.3.7, `platform/demo.py`).

    Das Modul stellt Konten, Unternehmen, Knoepfe und den naechtlichen Zeitplan; die Daten legen die
    Module selbst an (`register_demo_data`). Alles wirkt nur, wenn der Server mit `MODULSTACK_DEMO=1`
    gestartet ist - auf einer produktiven Instanz zeigt die Seite „keine Demo-Instanz“, jede Aktion
    antwortet 403 und der Zeitplan tut nichts.
    """

    name = "modules.demo.backend"
    label = "demo"
    verbose_name = "Demo"

    def ready(self):
        from core.backend.registry import register_router, register_schedule

        from . import service
        from .api import info_router, login_router, router

        # Verwalten nur mit Sitzung - ein Schluessel kommt nie an „Alles zuruecksetzen“.
        register_router("/demo", router, module="demo", session_only=True)
        # Der Hinweis in der Kopfzeile - fuer jedes Konto, auch wenn das Modul nur fuer Admins freigegeben ist.
        register_router("/demo/info", info_router, module="demo", everyone=True)
        # Die Zugaenge auf der Anmeldeseite - ohne Anmeldung, aber nur auf einer Demo und mit Schalter.
        register_router("/demo/login", login_router, module="demo", public=True)
        register_schedule("demo.nightly", label="demo.schedule.nightly", every=15, job=service.nightly, module="demo")
