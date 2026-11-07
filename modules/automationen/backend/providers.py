"""
Die Programme, in denen Automationen laufen - n8n, Activepieces, spaeter vielleicht Windmill.

Das Modul kennt keins davon. Eine Erweiterung (`extensions/n8n/`) meldet ihr Programm ueber
`public/` an (`register_provider`) und bringt ihre Vorlagen mit; das Modul zeigt den Katalog,
spielt ein, schaltet und entfernt - immer ueber den `Provider`.

Eine Vorlage ist ein Ordner `<vorlagen>/<modul>/<name>/` mit `vorlage.json`:

    {"version": "1.1.0", "needs": ["crm"], "events": ["crm.organization.created"],
     "setup": ["smtp"], "name": "WebSuite: Neuen Lead begrüßen"}

`events` sind Ereignisse, die Module anmelden (`register_event`) - etwa `crm.organization.created`
oder `crm.organization.status_changed` (seit CRM 0.9 gibt es keine Leads mehr; `crm.lead.*` meldet das
CRM bis 1.0 nur noch als Alias).

Titel und Beschreibung kommen aus den Texten der Erweiterung:
`automationen.<programm>.template.<modul>.<name>.title` und `….description`, ein Hinweis zum
Einrichten aus `automationen.<programm>.setup.<schluessel>`. Was das Programm sonst braucht
(der Workflow selbst), liegt daneben und geht nur die Erweiterung an.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from core.backend.i18n import tr


class ProviderError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann - etwa „n8n nicht erreichbar“."""


@dataclass(frozen=True)
class Template:
    #: `crm.neuer_lead` - Modul und Name, eindeutig je Programm.
    id: str
    provider: str
    version: str
    folder: Path
    #: Module, ohne die sie nicht passt; der Katalog zeigt sie dann nicht an.
    needs: tuple[str, ...] = ()
    #: Ereignisse des Core, die sie ausloesen. Leer: sie startet selbst (Zeitplan).
    events: tuple[str, ...] = ()
    #: Was im Programm noch einzutragen ist (Schluessel, etwa `smtp`).
    setup: tuple[str, ...] = ()
    #: Name im Programm selbst - dort gibt es kein `t()`.
    name: str = ""


@dataclass(frozen=True)
class Installed:
    """Was das Programm nach dem Einspielen zurueckgibt."""

    remote_id: str
    #: Wohin der Core die Ereignisse schickt - leer, wenn die Vorlage keine braucht.
    webhook_url: str = ""
    #: Pruefsumme des eingespielten Stands - spaeter fuer Updates ohne Ueberschreiben.
    checksum: str = ""
    #: Eingeschaltet? Fehlt im Programm noch etwas (ein Mail-Zugang), bleibt der Workflow aus
    #: und `problem` sagt, was - eingeschaltet wird spaeter in der WebSuite.
    active: bool = True
    problem: str = ""


@dataclass(frozen=True)
class Context:
    """Was eine Erweiterung beim Einspielen von der WebSuite braucht."""

    #: Unter dieser Adresse erreicht das Programm die WebSuite (`/api/…`).
    base_url: str
    #: Stellt einen Schluessel fuer `/api` aus (Konto dessen, der einspielt) - einmal je Programm.
    issue_key: Callable[[str], str]
    #: Wer einspielt - fuer Programme, deren Vorlagen als eigene Regel laufen (`public.add_rule`).
    user: object = None


@dataclass(frozen=True)
class External:
    """
    Eine Automation, die im Programm selbst lebt - nicht aus einer Vorlage der WebSuite, sondern
    dort angelegt (eine Benachrichtigung in Frappe, ein Zeitplan). Die Liste zeigt sie neben den
    eingespielten; schalten geht nur, wenn `switchable` ist, bearbeitet wird im Programm (`url`).
    """

    #: Eindeutig je Programm; das Programm bekommt sie beim Schalten zurueck.
    id: str
    name: str
    #: Schluessel fuer `t()`, etwa `automationen.frappe.kind.notification`.
    kind: str
    enabled: bool
    switchable: bool = False
    #: Worauf sie wirkt (ein DocType, eine Tabelle) und aus welcher App - leer, wenn unbekannt.
    subject: str = ""
    app: str = ""
    url: str = ""
    #: Kurz, was sie tut (Kanal, Ereignis, Rhythmus) - schon in Worten, ohne `t()`.
    detail: str = ""
    last_run_at: str = ""
    last_error: str = ""


@dataclass(frozen=True)
class Provider:
    name: str
    #: Schluessel fuer `t()`.
    label: str
    templates: Path
    #: Ist das Programm verbunden?
    ready: Callable[[], bool]
    install: Callable[[Template, Context], Installed]
    set_active: Callable[[str, bool], None]
    remove: Callable[[str], None]
    edit_url: Callable[[str], str]
    module: str = ""
    #: Die letzten Laeufe: `[{id, status, started_at, stopped_at, url}]`, `status` ist `success`,
    #: `error`, `running` oder `waiting`. Ohne: das Programm zeigt keine.
    runs: Callable[[str, int], list[dict]] | None = None
    #: Pruefsumme des Stands im Programm - gleich der beim Einspielen heisst: unveraendert.
    fingerprint: Callable[[str], str] | None = None
    #: Eine neue Fassung der Vorlage an Ort und Stelle einspielen (dieselbe Kennung, derselbe Webhook).
    replace: Callable[[Template, Context, str], Installed] | None = None
    #: Eine neue Fassung neben die veraenderte alte stellen; die alte bleibt ausgeschaltet stehen.
    copy: Callable[[Template, Context, str], Installed] | None = None
    #: Die Automationen, die im Programm selbst angelegt sind (`External`) - ohne: das Programm
    #: zeigt nur Eingespieltes. `set_external_enabled(id, an)` schaltet eine davon.
    external: Callable[[], list[External]] | None = None
    set_external_enabled: Callable[[str, bool], None] | None = None
    #: `rules=True`: die Vorlagen werden eigene Regeln der WebSuite (`public.add_rule`), kein
    #: Workflow im Programm - die Liste zeigt dann Laeufe statt Zustellung.
    extra: dict = field(default_factory=dict)


#: Name -> Programm, in der Reihenfolge der Anmeldung.
PROVIDERS: dict[str, Provider] = {}


def register_provider(provider: Provider) -> None:
    if provider.name in PROVIDERS:
        raise ValueError(tr("Das Programm {name} ist schon angemeldet.", name=repr(provider.name)))
    PROVIDERS[provider.name] = provider


def _names(data: dict, key: str, where: Path) -> tuple[str, ...]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(tr("{where}: {key} ist eine Liste von Namen.", where=where, key=repr(key)))
    return tuple(value)


def read_templates(provider: Provider) -> list[Template]:
    """Die Vorlagen eines Programms - ein Ordner je Vorlage, sortiert nach Modul und Name."""
    out = []
    for path in sorted(provider.templates.glob("*/*/vorlage.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        folder = path.parent
        out.append(Template(
            id=f"{folder.parent.name}.{folder.name}", provider=provider.name, version=str(data.get("version", "")),
            folder=folder, needs=_names(data, "needs", path), events=_names(data, "events", path),
            setup=_names(data, "setup", path), name=str(data.get("name") or folder.name),
        ))
    return out
