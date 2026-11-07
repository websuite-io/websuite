from django.apps import AppConfig


class ApiKeysConfig(AppConfig):
    """
    API-Schluessel fuer Dritte - eine Erweiterung des Core (`core.api_keys`,
    docs/roadmap/v1-3-2/core-und-websuite.md): Schluessel anlegen (`/api/api-keys`) und mit ihnen
    die API und MCP erreichen.

    Die Tabelle (`ApiKey`), das Pruefen eines Geheimnisses, die Liste der eigenen Zugaenge und das
    Widerrufen bleiben im Core (`platform/access.py`) - widerrufen muss immer gehen. Nur mit
    Sitzung (`session_only`): wer einen Schluessel erbeutet, stellt sich damit keinen weiteren aus.
    Aus heisst aus: die Art `key` gilt nicht mehr (`register_access_kind`), auch fuer schon
    ausgestellte Schluessel; Anlegen antwortet mit 404.
    """

    name = "core.extensions.api_keys.backend"
    label = "core_api_keys"
    verbose_name = "Core: API-Schlüssel"

    def ready(self):
        from core.backend.platform.models import ApiKey
        from core.backend.registry import register_access_kind, register_router

        from . import keys_api

        module = "core.api_keys"
        register_access_kind(ApiKey.KEY, module=module)
        register_router("/api-keys", keys_api.router, module=module, session_only=True)
