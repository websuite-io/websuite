"""
Antwortwege neben den Modellen (KI 1.1) - ein kleines Register, Muster wie `providers.py`.

Ein Antwortweg bietet im Chat eigene Eintraege neben den Modellen des KI-Dienstes an, etwa die
Agenten von `ki.n8n` (Workflows in n8n). Seine Kennungen beginnen mit seinem Praefix und einem
Doppelpunkt (`agent:<uuid>`); nur angemeldete Praefixe gelten, damit Modellnamen mit Doppelpunkt
(`llama3:8b` bei Ollama) Modelle bleiben.

Die Reihenfolge der Pruefung im Chat (`api.py`), immer **vor** der Verbindung `ki`:

1. Praefix angemeldet? Sonst ist es ein Modell - der heutige Weg.
2. Erweiterung aus → 409 (nie still auf ein Modell zurueck).
3. Nicht unter `choices(user)` → 403, ohne den Dienst zu fragen.

Ein Antwortweg bekommt keine Werkzeuge der WebSuite und nur Fragen und Antworten als Text (`Ask`),
nie den System-Prompt oder Ergebnisse von Werkzeugen. Seine Antwort ist ein `gateway.Pieces`.

Aus heisst aus: ein Antwortweg traegt sein Modul (`ki.n8n`); ist es abgeschaltet, gibt es seine
Eintraege nicht, und das Register fragt ihn nicht.
"""

from dataclasses import dataclass, field
from typing import Callable

from core.backend.registry import RegistryError
from core.backend.registry.state import is_enabled


@dataclass(frozen=True)
class Choice:
    """Ein Eintrag im Modell-Menue - nie mit Adresse oder Schluessel."""

    id: str
    label: str
    description: str = ""

    def public(self) -> dict:
        return {"id": self.id, "label": self.label, "description": self.description}


@dataclass(frozen=True)
class Ask:
    """Was ein Antwortweg bekommt - am Server gebaut, nichts davon aus dem Browser ungeprueft."""

    user: object
    #: Die gewaehlte Kennung (`agent:<uuid>`), schon gegen `choices` geprueft.
    choice: str
    #: Die Unterhaltung - als stabile Sitzung beim Dienst.
    conversation_id: str
    #: Die aktuelle Frage.
    question: str
    #: Fruehere Fragen und Antworten (`{"role": "user"|"assistant", "content"}`), ohne die aktuelle.
    history: list = field(default_factory=list)
    #: Bis dahin (`limits.now()`) laeuft die Antwort.
    deadline: float | None = None
    #: Eine Kennung je Anfrage - fuer die Protokolle beider Seiten.
    request_id: str = ""

    def seconds_left(self) -> float:
        """So lange darf der Antwortweg noch warten (die Frist des Chats, `limits.answer_seconds`)."""
        from . import limits

        return max(0.0, self.deadline - limits.now()) if self.deadline is not None else float(limits.answer_seconds())


@dataclass(frozen=True)
class Engine:
    prefix: str
    module: str
    #: `(user) -> list[Choice]` - was dieses Konto waehlen darf.
    choices: Callable
    #: `(Ask) -> Pieces` - setzt die Anfrage sofort ab; `GatewayError`, wenn der Dienst nicht will.
    stream: Callable
    #: Der Name der Gruppe im Menue: `() -> str`, uebersetzt beim Aufruf.
    label: Callable | None = None


ENGINES: dict[str, Engine] = {}


def register_engine(prefix: str, *, module: str, choices: Callable, stream: Callable,
                    label: Callable | None = None) -> None:
    if not prefix or ":" in prefix:
        raise RegistryError(f"Ein Praefix ist ein Wort ohne Doppelpunkt, nicht {prefix!r}.")
    if prefix in ENGINES:
        raise RegistryError(f"Den Antwortweg {prefix!r} hat {ENGINES[prefix].module!r} schon angemeldet.")
    if not module.startswith("ki."):
        raise RegistryError(f"Einen Antwortweg meldet nur eine Erweiterung der KI an, nicht {module!r}.")
    ENGINES[prefix] = Engine(prefix=prefix, module=module, choices=choices, stream=stream, label=label)


def find(model_id: str) -> Engine | None:
    """Der Antwortweg dieser Kennung - auch wenn er abgeschaltet ist (dann 409, nicht „Modell“)."""
    prefix, colon, _rest = (model_id or "").partition(":")
    return ENGINES.get(prefix) if colon else None


def active(engine: Engine) -> bool:
    return is_enabled(engine.module)


def choices_for(user) -> list[Choice]:
    """Alle Eintraege der eingeschalteten Antwortwege fuer dieses Konto."""
    found: list[Choice] = []
    for engine in ENGINES.values():
        if active(engine):
            found.extend(c for c in engine.choices(user) if c.id.startswith(f"{engine.prefix}:"))
    return found


def choice_for(engine: Engine, user, model_id: str) -> Choice | None:
    return next((c for c in engine.choices(user) if c.id == model_id), None)
