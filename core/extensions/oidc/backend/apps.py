from django.apps import AppConfig


class OidcConfig(AppConfig):
    """
    Anmeldung ueber einen OIDC-Anbieter - eine Erweiterung des Core (`core.oidc`,
    docs/roadmap/v1-3-2/core-und-websuite.md). Fuer WebSuite: Libre Workspace.

    `oidc.py` bringt den Weg (`/api/auth/oidc/login`, `/callback`) und meldet den Dienst an
    (`register_login_provider`); die Anmeldeseite und die Freigabeseite von MCP fragen nur die
    Registry. Eingerichtet wird ueber `MODULSTACK_OIDC_*` (`config/settings.py`), Name, Scopes und
    Admin-Gruppe kommen aus dem Produkt (`oidc` in `product.json`). Die Verknuepfung Konto ↔ Anbieter
    (`OidcIdentity`) bleibt im Core. Aus heisst aus: kein Knopf, die Wege antworten mit 404; die
    Anmeldung mit Passwort bleibt immer.
    """

    name = "core.extensions.oidc.backend"
    label = "core_oidc"
    verbose_name = "Core: Anmeldung über OIDC"

    def ready(self):
        from core.backend.registry import register_login_provider, register_router

        from .oidc import oidc_router, public_config

        module = "core.oidc"
        register_router("/auth/oidc", oidc_router, module=module, public=True)
        register_login_provider("oidc", config=public_config, module=module)
