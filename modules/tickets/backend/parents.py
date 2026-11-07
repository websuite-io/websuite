"""
Woran ein neues Ticket haengt, wenn es nicht (nur) die Organisation ist (Nummern Stufe 3, CRM 0.7).

Die Tickets kennen keine Projekte. Die Erweiterung `projekte.tickets` meldet sich hier an
(`register_ticket_parent` in `tickets/public`); solange sie an ist, bekommt jedes neue Ticket mit
Organisation ein Projekt - das gewaehlte oder das Projekt „Support“ der Organisation - und seine
Nummer beginnt mit dem Projekt (`O10012P1001PR4T1`). Ohne sie gilt die Organisation (`O10012T5`).

Ein Anbieter hat `place(ticket, choice, hint) -> Placement | None`:

- `choice`: was der Aufrufer gewaehlt hat (die id eines Projekts, `Ticket.project_id`) - oder leer;
- `hint`: der Teil vor `T{n}`, wenn der Aufrufer ihn kennt (`Ticket.parent_hint`, das Kunden-Portal);
- Rueckgabe: `Placement(prefix, attach)` - `prefix` steht vor `T{n}`, `attach(ticket)` laeuft nach
  dem Speichern in derselben Transaktion (die Zuordnung). `None`: keine Zuordnung (etwa ohne
  Organisation), es gilt die Organisation.

Wirft `place` einen `DataRuleError` (Projekt gibt es nicht, andere Organisation), wird nichts angelegt -
auf jedem Weg gleich: API, MCP, Formulare, Portal, Abgleich.
"""

from dataclasses import dataclass
from typing import Callable

from core.backend.registry.state import is_enabled

_PARENT: dict = {}


@dataclass
class Placement:
    prefix: str
    attach: Callable


def register_ticket_parent(provider, *, module: str) -> None:
    """Wer neue Tickets einordnet - gilt nur, solange `module` eingeschaltet ist."""
    _PARENT["provider"], _PARENT["module"] = provider, module


def provider():
    found = _PARENT.get("provider")
    return found if found is not None and is_enabled(_PARENT["module"]) else None
