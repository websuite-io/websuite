"""
Welche Anmeldedienste es gibt - angemeldet von Erweiterungen (`register_login_provider`, etwa
`core.oidc`). Der Core kennt keinen beim Namen der Erweiterung; er fragt hier, ob einer an und
eingerichtet ist (Knopf auf der Anmeldeseite, Freigabeseite von MCP).
"""

from core.backend.registry import LOGIN_PROVIDERS
from core.backend.registry.state import is_enabled


def active_config(name: str) -> dict | None:
    """Was die Anmeldeseite ueber den Dienst wissen darf - `None`, wenn es ihn nicht gibt, er aus
    oder nicht eingerichtet ist."""
    provider = LOGIN_PROVIDERS.get(name)
    if provider is None or (provider.module != "core" and not is_enabled(provider.module)):
        return None
    return provider.config()
