"""
Woher der Chat Adresse und Schluessel eines KI-Dienstes bekommt - ein kleines Register.

Die Reihenfolge (kleines `order` zuerst):

1. `connection` (0) - die Verbindung der Art `ki`, die ein Administrator in den Einstellungen der KI
   **gewaehlt** hat (gemeinsam fuers Team);
2. `libreworkspace` (10, Erweiterung `ki.libreworkspace`) - Adresse und Schluessel **je Konto** vom
   KI-Gateway von Libre Workspace, wenn das Konto dort eine Stufe hat;
3. `only_connection` (100) - ohne Wahl die einzige Verbindung der Art `ki`.

Liefert keiner etwas, geht der Chat nicht (409). Erweiterungen melden sich ueber
`modules/ki/public/` an.

Aus heisst aus: ein Anbieter traegt sein Modul (`ki.libreworkspace`); ist es abgeschaltet,
fragt das Register ihn nicht.
"""

from dataclasses import dataclass, field
from typing import Callable

from core.backend.registry import RegistryError
from core.backend.registry.state import is_enabled


@dataclass(frozen=True)
class Access:
    """Wohin der Chat spricht - OpenAI-kompatibel. Der Schluessel verlaesst den Server nie."""

    base_url: str
    api_key: str = field(default="", repr=False)
    #: Das Vorgabe-Modell, wenn die Unterhaltung keines gewaehlt hat.
    model: str = ""
    #: Welcher Anbieter das geliefert hat - fuer die Zwischenspeicher, nie fuer den Browser.
    source: str = ""
    #: Was die Einstellungen dazu zeigen duerfen (Name der Verbindung, Stufe) - nie der Schluessel.
    detail: str = ""
    #: Wer fragt - geht als `user` an den Dienst, damit ein Gateway je Benutzer zaehlen kann.
    user: str = ""


@dataclass(frozen=True)
class Provider:
    name: str
    #: `(user) -> Access | None` - `None`: fuer dieses Konto nichts (dann fragt das Register weiter).
    resolve: Callable
    module: str
    #: Kleiner fragt zuerst.
    order: int = 100
    #: Der Name in den Einstellungen: `() -> str`, uebersetzt beim Aufruf (`lambda: tr("…")`).
    label: Callable | None = None


PROVIDERS: dict[str, Provider] = {}


def register_provider(name: str, resolve: Callable, *, module: str, order: int = 100,
                      label: Callable | None = None) -> None:
    if name in PROVIDERS:
        raise RegistryError(f"Den KI-Anbieter {name!r} hat {PROVIDERS[name].module!r} schon angemeldet.")
    if module != "ki" and not module.startswith("ki."):
        raise RegistryError(f"Einen KI-Anbieter meldet nur die KI oder eine ihrer Erweiterungen an, nicht {module!r}.")
    PROVIDERS[name] = Provider(name=name, resolve=resolve, module=module, order=order, label=label)


def resolve_for(user) -> tuple[Provider, Access] | None:
    """Der erste Anbieter, der fuer dieses Konto etwas liefert, mit dem, was er liefert."""
    for provider in sorted(PROVIDERS.values(), key=lambda p: p.order):
        if provider.module != "ki" and not is_enabled(provider.module):
            continue
        access = provider.resolve(user)
        if access is not None and access.base_url:
            return provider, access
    return None


def access_for(user) -> Access | None:
    """Wohin der Chat fuer dieses Konto spricht - oder `None` (dann geht der Chat nicht)."""
    found = resolve_for(user)
    return found[1] if found else None


# --- Der eingebaute Anbieter: die Verbindung `ki` --------------------------------------------


def _settings_choice() -> str:
    from .models import KiSettings

    return KiSettings.load().connection_id


def chosen_connection():
    """Die gewaehlte Verbindung - oder, solange keine gewaehlt ist, die einzige der Art `ki`."""
    from core.backend.platform import connections

    chosen = _settings_choice()
    return connections.get(chosen, "ki") if chosen else _only_connection()


def _only_connection():
    from core.backend.platform.models import Connection

    found = list(Connection.objects.filter(kind="ki")[:2])
    return found[0] if len(found) == 1 else None


def _access(connection) -> Access | None:
    if connection is None or not connection.url:
        return None
    return Access(base_url=connection.url.rstrip("/"), api_key=connection.secret,
                  model=str((connection.options or {}).get("model") or ""), source=f"connection:{connection.pk}",
                  detail=connection.label)


def from_connection(user) -> Access | None:
    """Die in den Einstellungen gewaehlte Verbindung - sie geht allem vor."""
    from core.backend.platform import connections

    chosen = _settings_choice()
    return _access(connections.get(chosen, "ki")) if chosen else None


def from_only_connection(user) -> Access | None:
    """Ohne Wahl die einzige Verbindung der Art `ki` - erst, wenn sonst keiner etwas liefert."""
    return None if _settings_choice() else _access(_only_connection())
