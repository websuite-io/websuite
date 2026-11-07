from django.apps import AppConfig


class McpConfig(AppConfig):
    """
    MCP: modulstack.app als Werkzeugkasten fuer KI-Assistenten (Claude Code, claude.ai) - eine
    Erweiterung des Core (`core.mcp`, docs/roadmap/v1-3-2/core-und-websuite.md).

    - `server.py` - der Endpunkt `/mcp` (Streamable HTTP, zustandslos, JSON).
    - `oauth.py` - Anmeldung fuer Dienste wie claude.ai: Metadaten, Registrierung,
      Freigabeseite, Token.

    Die Werkzeuge bringen die Module mit (`register_mcp_tools` im Core - auch die Regeln der
    Automationen nutzen sie, darum bleibt die Registry im Core). Die Tabellen der Anmeldung
    (`ApiKey`, `OAuthClient`, `OAuthCode`) bleiben im Core: der API-Schluessel verweist auf den
    Dienst. Aus heisst aus: `/mcp`, `/oauth/…` und `/.well-known/oauth-…` antworten mit 404
    (`register_urls`), die Einstellungen zeigen MCP nicht.

    Ausserhalb von `/api`, weil die Adressen der Metadaten an der Wurzel stehen muessen
    (RFC 8414, RFC 9728).
    """

    name = "core.extensions.mcp.backend"
    label = "core_mcp"
    verbose_name = "Core: MCP"

    def ready(self):
        from django.urls import path, re_path

        from core.backend.platform.models import ApiKey
        from core.backend.registry import register_access_kind, register_urls

        from . import oauth
        from .server import mcp_endpoint

        register_urls([
            path("mcp", mcp_endpoint),
            path("mcp/", mcp_endpoint),
            re_path(r"^\.well-known/oauth-protected-resource(?P<suffix>/.*)?$", oauth.protected_resource),
            re_path(r"^\.well-known/oauth-authorization-server(?P<suffix>/.*)?$", oauth.authorization_server),
            path("oauth/register", oauth.register),
            path("oauth/authorize", oauth.authorize),
            path("oauth/token", oauth.token),
        ], module="core.mcp")
        # Die Tokens, die claude.ai per OAuth bekommt - gelten nur, solange MCP an ist.
        register_access_kind(ApiKey.OAUTH, module="core.mcp")
