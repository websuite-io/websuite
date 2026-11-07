from django.apps import AppConfig


class DokuConfig(AppConfig):
    """
    Die Doku als App - die gebaute Website (`mkdocs build`) im iFrame.

    Ausgeliefert wird sie vom Core unter `/docs/` (`core/backend/platform/docs_view.py`),
    nur für Angemeldete. Das Modul selbst bringt nur den Eintrag im App-Menü und die
    Seite mit; ein Backend braucht es nicht über diesen Eintrag hinaus.
    """

    name = "modules.doku.backend"
    label = "doku"
    verbose_name = "Doku"
