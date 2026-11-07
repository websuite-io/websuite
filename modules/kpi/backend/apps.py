from django.apps import AppConfig


class KpiConfig(AppConfig):
    """
    KPI - Auswertungen ueber den Ereignisspeicher des Core, zusammengeklickt statt programmiert:
    Zeitreihe, Trichter, Liegezeit, Haeufigkeit, Liste (`core/backend/platform/event_query.py`).

    Eigene Tabelle: die gespeicherten Auswertungen (`Insight`). Wer das Modul sieht, sagt die
    Freigabe je Modul (Vorgabe: nur Administratoren); nach einzelnen Personen auswerten nur mit dem
    Recht `kpi.people`.
    """

    name = "modules.kpi.backend"
    label = "kpi"
    verbose_name = "KPI"

    def ready(self):
        from core.backend.registry import register_right, register_router

        from .api import router

        register_router("/kpi", router, module="kpi")
        # Nach Personen auswerten (wer hat was getan) - vergeben unter Einstellungen → Gruppen.
        register_right("kpi.people", module="kpi")

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("kpi", create=demo.create, label="demo.data.kpi", order=60, after=("crm", "tickets"))

        # Leistungstest (Core 1.3.8) - Messpunkte mit Grenzen (`loadchecks.py`).
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("kpi", check["name"], **{k: v for k, v in check.items() if k != "name"})
