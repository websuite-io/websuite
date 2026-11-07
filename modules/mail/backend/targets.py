"""
Ziele, an die eine Mail gehaengt werden kann - angeboten von Erweiterungen (`mail/public`).

Mail kennt kein CRM und keine Tickets. Eine Erweiterung meldet ein Ziel an (`crm.organization`) mit

- `search(user, text, limit) -> [{"id", "label", "detail"}]` - nur, was das Konto sehen darf,
- `describe(target_id) -> {"label", "href"} | None` - Name und Pfad der App (oder `None`: weg),
- `allowed(user, target_id) -> bool` - darf das Konto die Mail dort anhaengen (sieht es das Ziel?),
- `visible(user, target_id) -> bool` (wahlweise) - sieht das Konto das Ziel; sonst zeigt die Mail die
  Zuordnung nicht (ein Postfach fuer alle Unternehmen verriete sonst Namen aus fremden Unternehmen).

Ein Ziel gilt nur, solange seine Erweiterung an ist (`is_enabled(module)`) - aus heisst aus: keine
Treffer, keine Anzeige, kein Anhaengen.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.backend.registry import RegistryError
from core.backend.registry.state import is_enabled


@dataclass(frozen=True)
class LinkTarget:
    name: str
    label: str
    module: str
    search: object
    describe: object
    allowed: object
    visible: object = None


TARGETS: dict[str, LinkTarget] = {}


def register_link_target(name: str, *, label: str, module: str, search, describe, allowed, visible=None) -> None:
    if name in TARGETS:
        raise RegistryError(f"Das Ziel {name!r} ist schon von {TARGETS[name].module!r} angemeldet.")
    TARGETS[name] = LinkTarget(name=name, label=label, module=module, search=search, describe=describe,
                               allowed=allowed, visible=visible)


def active(name: str) -> LinkTarget | None:
    target = TARGETS.get(name)
    return target if target is not None and is_enabled(target.module) else None


def active_targets() -> list[LinkTarget]:
    return [t for t in TARGETS.values() if is_enabled(t.module)]
