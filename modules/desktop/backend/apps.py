from django.apps import AppConfig


class DesktopConfig(AppConfig):
    """
    Der Desktop - Fenster und Taskleiste ueber jeder Seite. Links und Support in der
    Kopfzeile bringt die Erweiterung `desktop.support`.

    Ein System-Modul: es erscheint nicht als App, sondern belegt die
    Steckplaetze `overlay`, `header-start` und `header-end` (Core 1.0.2). Seit 0.4 merkt sich
    das Konto seine Fenster (`/api/desktop/windows`, in `ModuleSettings` des Core) - eine eigene
    Tabelle braucht der Desktop dafuer nicht.
    """

    name = "modules.desktop.backend"
    #: Das Label ist `desktop`: daran haengen die Migrationen (die Tabelle hat die Erweiterung).
    label = "desktop"
    verbose_name = "Desktop"

    def ready(self):
        from core.backend.registry import register_router

        from .frame_api import router as frame_router
        from .windows_api import router

        register_router("/desktop/windows", router, module="desktop")
        # Ein Abruf fremder Adressen (nur Kopfzeilen, nur ins Internet): nur mit Sitzung, nicht in der Demo.
        register_router("/desktop/frame", frame_router, module="desktop", session_only=True)

        # Demo-Daten (Desktop 1.0): offene Fenster der Demo-Konten - nur auf einer Demo-Instanz.
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("desktop", create=demo.create, clear=demo.clear, label="desktop.demo.data", order=90)
