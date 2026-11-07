from django.apps import AppConfig


class ZugaengeConfig(AppConfig):
    """
    Zugänge - Zugangsdaten sicher teilen, später der Tresor je Kunde (`docs/module/zugaenge/`).

    Das Modul speichert keine Geheimnisse und kennt keinen Tresor: den bringen Erweiterungen
    (`zugaenge.vaultwarden`) über die Plätze `zugaenge.share` und `zugaenge.settings` mit.
    """

    name = "modules.zugaenge.backend"
    label = "zugaenge"
    verbose_name = "Zugänge"
