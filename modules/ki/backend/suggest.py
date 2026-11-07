"""
Vorschlaege an Textfeldern (KI 0.2) - woher der Kontext kommt: ein kleines Register.

Das Feld gehoert einem anderen Modul (die Antwort auf ein Ticket, die Mail an eine Organisation).
Das Modul kennt die KI nicht und haengt nicht von ihr ab; es bietet nur einen Platz neben dem Feld
an (`<Contributions name="tickets.reply.assist" …>`). Den Rest bringt **eine Erweiterung des
Moduls** mit `depends_on: ["ki"]` (`tickets.ki`, `crm.ki`): sie fuellt den Platz mit dem Knopf
der KI und meldet hier an, was sie fuer ein Objekt als Kontext liefert. So zeigt keine Abhaengigkeit
von der KI weg, keine im Kreis, und ohne KI wird die Erweiterung gar nicht geladen.

Jeder Anbieter bekommt das Konto und prueft selbst, ob es das Objekt sehen darf - die Anfrage geht
nie an ihm vorbei. Davor prueft das Register fuer alle gleich: die Erweiterung ist an
(`is_enabled`), das Konto darf ihr Modul sehen (`is_allowed`) und ist kein Portal-Konto.

Aus heisst aus: ist die Erweiterung aus, gibt es ihren Kontext nicht (404), und der Knopf fehlt.
"""

from dataclasses import dataclass
from typing import Callable

from core.backend.registry import RegistryError
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled

#: So viel Kontext geht hoechstens mit (Zeichen) - mehr wird vorn gekuerzt, das Neueste bleibt.
MAX_CONTEXT = 24_000


@dataclass(frozen=True)
class Option:
    """Ein Schalter am Kontext (etwa „interne Notizen mitsenden“) - aus, solange niemand ihn setzt."""

    name: str
    #: `() -> str`, uebersetzt beim Aufruf (`lambda: tr("…")`).
    label: Callable
    #: `() -> str` fuer den Tooltip - oder `None`.
    hint: Callable | None = None


@dataclass(frozen=True)
class Context:
    """Was an die KI geht - genau so steht es vor dem Senden da."""

    #: Wovon die Rede ist, fuer die Kopfzeile: „T12 Drucker streikt“.
    title: str
    #: Was die KI tun soll: „Schreibe eine Antwort an den Kunden auf dieses Ticket.“
    task: str
    #: Der Kontext als Text.
    text: str


@dataclass(frozen=True)
class ContextProvider:
    kind: str
    #: `(user, object_id: str, field: str, options: dict[str, bool]) -> Context | None` -
    #: `None`: gibt es nicht oder darf dieses Konto nicht sehen (dann 404, nicht 403).
    build: Callable
    module: str
    #: Welche Felder es dafuer gibt (`reply`, `email`) - jedes mit eigener Aufgabe.
    fields: tuple[str, ...]
    options: tuple[Option, ...] = ()


CONTEXTS: dict[str, ContextProvider] = {}


def register_context(kind: str, build: Callable, *, module: str, fields, options=()) -> None:
    """
    Einen Kontext anmelden - im `ready()` der Erweiterung, mit ihrer Kennung als `module`.
    `kind` beginnt mit dem Modul der Erweiterung (`tickets.ticket` fuer `tickets.ki`).
    """
    if kind in CONTEXTS:
        raise RegistryError(f"Den Kontext {kind!r} hat {CONTEXTS[kind].module!r} schon angemeldet.")
    if kind.split(".", 1)[0] != module.split(".", 1)[0] or "." not in kind:
        raise RegistryError(f"Der Kontext {kind!r} gehoert nicht zu {module!r} - er heisst `<modul>.<art>`.")
    fields = tuple(fields)
    if not fields:
        raise RegistryError(f"Der Kontext {kind!r} nennt kein Feld.")
    CONTEXTS[kind] = ContextProvider(kind=kind, build=build, module=module, fields=fields, options=tuple(options))


def provider_for(kind: str, user) -> ContextProvider | None:
    """Der Anbieter fuer diese Art - nur, wenn er an ist und das Konto sein Modul sehen darf."""
    from core.backend.platform.portal import is_portal

    provider = CONTEXTS.get(kind)
    if provider is None or not is_enabled(provider.module) or not is_allowed(user, provider.module):
        return None
    if is_portal(user):
        return None
    return provider


def clip(text: str, limit: int = MAX_CONTEXT) -> str:
    """Zu langen Kontext vorn kuerzen - der Verlauf steht aelteste zuerst, das Neueste zaehlt."""
    text = text.strip()
    return text if len(text) <= limit else "…\n" + text[-limit:].lstrip()


def build_context(provider: ContextProvider, user, object_id: str, field: str, options: dict) -> Context | None:
    known = {o.name for o in provider.options}
    chosen = {name: bool(options.get(name)) for name in known}
    context = provider.build(user, str(object_id), field, chosen)
    if context is None:
        return None
    return Context(title=context.title[:300], task=context.task.strip(), text=clip(context.text))


def options_out(provider: ContextProvider, options: dict) -> list[dict]:
    return [{"name": o.name, "label": o.label(), "hint": o.hint() if o.hint else "", "value": bool(options.get(o.name))}
            for o in provider.options]


def messages_for(context: Context, *, instruction: str = "", draft: str = "") -> list[dict]:
    """
    Was an den Dienst geht: eine Anweisung fuer das Modell (Aufgabe) und eine Nachricht mit Kontext,
    Entwurf und Anweisung des Kontos - alles, was die Seite vorher gezeigt hat.
    """
    from core.backend.i18n import tr

    system = tr(
        "Du hilfst dem Team, einen Text zu schreiben. Antworte nur mit dem fertigen Text - ohne Einleitung, "
        "ohne Erklärung, ohne Markdown. Schreibe in der Sprache des Kontexts. Erfinde keine Zusagen, Termine "
        "oder Preise, die nicht im Kontext stehen."
    )
    parts = [context.text]
    if draft.strip():
        parts.append(tr("Bisheriger Entwurf:") + "\n" + draft.strip())
    if instruction.strip():
        parts.append(tr("Anweisung:") + " " + instruction.strip())
    return [{"role": "system", "content": f"{system}\n\n{context.task}"}, {"role": "user", "content": "\n\n".join(parts)}]
