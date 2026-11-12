"""
Wo Module sich eintragen.

Vorher war die Liste der Tabellen ein Modul-Dict in der Fach-App, und ein
zweites Modul haette in *diese* Datei schreiben muessen. Jetzt gibt es eine
Stelle, die nichts ueber die Module weiss, und jedes Modul traegt sich in seinem
eigenen `AppConfig.ready()` ein.

Warum `ready()` und kein Import-Seiteneffekt: Django ruft es genau einmal, nach
dem Laden aller Modelle und vor dem ersten Request. Frueher gaebe es noch keine
Modelle, spaeter waere die API schon gebaut.

Die Registry ist bewusst *nicht* leerbar. Ein **abgeschaltetes** Modul bleibt
eingetragen; dass keine Anfrage es erreicht, regeln `registry/state.py` und die
Tuer in `platform/module_gate.py`. Ein **deinstalliertes** Modul steht nach dem
Neustart nicht mehr in INSTALLED_APPS - dann laeuft sein `ready()` gar nicht
erst. Eine Registry, aus der man zur Laufzeit Eintraege entfernt, waere ein
Zustandsproblem ohne Gewinn.
"""

import functools
import threading
from dataclasses import dataclass, replace


class RegistryError(RuntimeError):
    """Zwei Module wollen denselben Namen. Laut scheitern, nicht still gewinnen."""


# --- Tabellen --------------------------------------------------------------

#: Name auf der Leitung -> Table. Was hier steht, ist ueber `/api/db/<name>`
#: erreichbar; was nicht hier steht, existiert fuer den Browser nicht.
TABLES: dict[str, object] = {}

#: Welches Modul welche Tabelle beigetragen hat. Fuer Fehlermeldungen und
#: dafuer, beim Deinstallieren zu wissen, was wieder verschwinden muss.
TABLE_OWNERS: dict[str, str] = {}

#: Eigene Tabellen aendern `TABLES` zur Laufzeit, waehrend andere Threads lesen. Geschrieben wird
#: nur unter diesem Lock; wer durchgeht, nimmt eine Kopie (`all_tables`), nie `TABLES` selbst -
#: sonst scheitert das Lesen mit „dictionary changed size during iteration“.
_TABLES_LOCK = threading.RLock()


def all_tables() -> dict:
    """Eine Kopie von `TABLES` zum Durchgehen. Fuer einen einzelnen Namen genuegt `TABLES.get`."""
    with _TABLES_LOCK:
        return dict(TABLES)


def dynamic_table_names() -> tuple[str, ...]:
    """Die Namen der eigenen Tabellen, sortiert - eine Kopie von `DYNAMIC_TABLES`."""
    with _TABLES_LOCK:
        return tuple(sorted(DYNAMIC_TABLES))


def register_table(name: str, table, *, module: str = "core") -> None:
    with _TABLES_LOCK:
        _register_table(name, table, module=module)


def _register_table(name: str, table, *, module: str) -> None:
    if name.startswith(DYNAMIC_PREFIX):
        raise RegistryError(f"Namen mit {DYNAMIC_PREFIX!r} gehoeren den eigenen Tabellen - {module!r} kann {name!r} "
                            "nicht anmelden.")
    if name in TABLES:
        raise RegistryError(
            f"Die Tabelle {name!r} ist schon von {TABLE_OWNERS.get(name, '?')!r} "
            f"belegt; {module!r} kann sie nicht noch einmal anmelden."
        )
    TABLES[name] = table
    TABLE_OWNERS[name] = module
    if getattr(table, "customizable", False):
        # Geht eine Zeile, gehen ihre Zusatzfelder mit - auf jedem Weg des Loeschens.
        from core.backend.database.custom_fields import watch_deletes

        watch_deletes(table.model)
    if getattr(table, "sharable", False):
        # Teilen mit Gruppen (Core 1.3.8): geht eine Zeile, gehen ihre Freigaben mit.
        from core.backend.database import sharing

        sharing.watch_deletes(table.model, name)


def register_tables(tables: dict, *, module: str = "core") -> None:
    for name, table in tables.items():
        register_table(name, table, module=module)


#: Tabellen, die zur Laufzeit aus der Datenbank kommen - die eigenen Tabellen (Core 1.3.4,
#: `database/custom_tables.py`). Die einzige Ausnahme von „nicht leerbar“: ein Admin legt sie an und
#: loescht sie ohne Neustart. Nur Namen mit `t_`, nur dem Core, und nie ueber eine Tabelle eines Moduls.
DYNAMIC_TABLES: set[str] = set()
DYNAMIC_PREFIX = "t_"


def set_dynamic_tables(tables: dict) -> list[str]:
    """
    Die eigenen Tabellen auf diesen Stand bringen: fehlende anmelden, geaenderte ersetzen, entfernte
    austragen. Ein Name, den schon ein Modul belegt, wird uebersprungen (laut im Ergebnis) - die
    Tabelle eines Moduls verdeckt keine Eingabe eines Admins und umgekehrt.
    """
    with _TABLES_LOCK:
        return _set_dynamic_tables(tables)


def _set_dynamic_tables(tables: dict) -> list[str]:
    skipped = []
    for name in list(DYNAMIC_TABLES - set(tables)):
        TABLES.pop(name, None)
        TABLE_OWNERS.pop(name, None)
        DYNAMIC_TABLES.discard(name)
    for name, table in tables.items():
        if not name.startswith(DYNAMIC_PREFIX) or (name in TABLES and name not in DYNAMIC_TABLES):
            skipped.append(name)
            continue
        if name not in DYNAMIC_TABLES and getattr(table, "customizable", False):
            from core.backend.database.custom_fields import watch_deletes

            watch_deletes(table.model)
        TABLES[name] = table
        TABLE_OWNERS[name] = "core"
        DYNAMIC_TABLES.add(name)
    return skipped


def table_owner(name: str) -> str | None:
    return TABLE_OWNERS.get(name)


# --- Router ----------------------------------------------------------------


@dataclass(frozen=True)
class RegisteredRouter:
    prefix: str
    router: object
    module: str
    #: Ohne Anmeldung erreichbar - etwa die Einrichtung, solange der Server
    #: unkonfiguriert ist. Braucht die Berechtigung `public` in `module.json`;
    #: was die Endpunkte selbst pruefen (Setup-Code), ist Sache des Moduls.
    public: bool = False
    #: Erreichbar fuer Portal-Konten (`platform/portal_gate.py`) - und nur solche Router.
    #: Braucht die Berechtigung `portal` in `module.json`; die Endpunkte pruefen selbst,
    #: wessen Daten sie herausgeben (`platform/portal.py`).
    portal: bool = False
    #: Ein Webhook: oeffentlich und **ohne CSRF-Pruefung** - fuer Aufrufe anderer Server
    #: (OpnForm, NocoDB …), die kein Zeichen aus einem Keks haben koennen. Nur zusammen mit
    #: `public`. Die Endpunkte weisen den Aufrufer selbst aus (Schluessel in der Adresse,
    #: Signatur) und duerfen sich nie auf eine Sitzung verlassen.
    webhook: bool = False
    #: Fuer jedes angemeldete Konto, auch wenn das Modul fuer seine Gruppen nicht freigegeben ist
    #: (`registry/access.py`) - fuer das Wenige, das andere Teile brauchen, etwa die Symbole der
    #: App-Kacheln eines Moduls, das sonst nur Administratoren sehen. Abgeschaltet bleibt zu.
    everyone: bool = False
    #: Nur mit Sitzung, nie mit einem API-Schluessel (`platform/access.py`) - fuer Heikles: Zugaenge
    #: zu anderen Diensten, Verwaltung eines Servers. Ein erbeuteter Schluessel kommt nicht hin.
    session_only: bool = False


#: Eigene Endpunkte der Module. Werden von `core.api` eingehaengt, sobald die
#: NinjaAPI gebaut wird - deshalb eine Liste und kein direkter `add_router`.
ROUTERS: list[RegisteredRouter] = []


def register_router(prefix: str, router, *, module: str = "core", public: bool = False, portal: bool = False,
                    webhook: bool = False, everyone: bool = False, session_only: bool = False) -> None:
    if any(entry.prefix == prefix for entry in ROUTERS):
        raise RegistryError(f"Der Pfad {prefix!r} ist schon belegt.")
    if webhook and not public:
        raise RegistryError(f"{prefix!r}: ein Webhook ist immer oeffentlich (`public=True`).")
    ROUTERS.append(RegisteredRouter(prefix, router, module, public, portal, webhook, everyone, session_only))


# --- Sicherung -------------------------------------------------------------

#: Beitraege zum Export und Import, je Modul einer. Die Reihenfolge entscheidet,
#: in welcher Folge geschrieben wird - Vorwaertsverweise innerhalb eines Moduls
#: loest das Modul selbst auf, ueber Modulgrenzen hinweg gibt es keine.
BACKUPS: list[object] = []


@dataclass(frozen=True)
class UrlContribution:
    """
    Adressen ausserhalb von `/api` - etwa `/mcp`, `/oauth/…` und `/.well-known/…`, die laut ihren
    Standards an der Wurzel stehen muessen (RFC 8414, RFC 9728).

    `patterns` sind Django-`path()`/`re_path()`. Der Core haengt sie in `config/urls.py` an und
    setzt eine Sperre davor: ist `module` aus, antworten sie mit 404 - wie `module_gate.py` fuer
    `/api`. Ein Modul nimmt dafuer `register_router`; dies ist fuer das, was nicht unter `/api` darf.
    """

    patterns: tuple
    module: str


URLS: list[UrlContribution] = []


def register_urls(patterns, *, module: str) -> None:
    URLS.append(UrlContribution(patterns=tuple(patterns), module=module))


@dataclass(frozen=True)
class LoginProvider:
    """
    Eine Anmeldung ueber einen fremden Dienst - etwa OIDC (`core.oidc`, Libre Workspace).

    `config() -> dict | None`: was die Anmeldeseite wissen darf (`{"label": …}`), oder `None`,
    solange der Dienst nicht eingerichtet ist. Den Weg selbst (Router, Rueckkehr) bringt die
    Erweiterung mit; der Core fragt nur hier, ob es einen Knopf gibt (`accounts/login_providers.py`).
    """

    name: str
    config: object
    module: str


LOGIN_PROVIDERS: dict[str, LoginProvider] = {}


def register_login_provider(name: str, *, config, module: str) -> None:
    if name in LOGIN_PROVIDERS:
        raise RegistryError(f"Der Anmeldedienst {name!r} ist schon von {LOGIN_PROVIDERS[name].module!r} belegt.")
    LOGIN_PROVIDERS[name] = LoginProvider(name=name, config=config, module=module)


# --- Arten von Zugaengen (Bearer) -----------------------------------------------

#: Art eines Zugangs (`ApiKey.kind`) -> wer ihn anbietet: `key` die Erweiterung `core.api_keys`,
#: `oauth` die Erweiterung `core.mcp`. Eine Art, die niemand anmeldet oder deren Anbieter aus ist,
#: laesst `access.find_key` nicht herein - aus heisst aus, auch fuer schon ausgestellte Zugaenge.
ACCESS_KINDS: dict[str, str] = {}


def register_access_kind(kind: str, *, module: str) -> None:
    if kind in ACCESS_KINDS and ACCESS_KINDS[kind] != module:
        raise RegistryError(f"Die Zugangsart {kind!r} ist schon von {ACCESS_KINDS[kind]!r} belegt.")
    ACCESS_KINDS[kind] = module


def register_backup(contribution, *, module: str = "core") -> None:
    # Das Modul gehoert an den Beitrag: die Sicherung eines Kontos nimmt nur Module, die es sehen
    # darf (`platform/backup.py`, `contributions(user)`).
    if not getattr(contribution, "module", None):
        contribution.module = module
    BACKUPS.append(contribution)


# --- MCP-Werkzeuge ---------------------------------------------------------


@dataclass(frozen=True)
class McpTool:
    """
    Ein Werkzeug, das eine KI ueber den MCP-Endpunkt aufrufen kann.

    Fachlich statt generisch: „Lead anlegen" versteht ein Modell, „schreibe in
    Tabelle crm_lead" nicht. Deshalb bringt jedes Modul seine Werkzeuge selbst
    mit, und der Core kennt nur ihre Form.

    `handler(user, arguments)` laeuft in einer Transaktion und mit
    `acting_as(user)`; was er zurueckgibt, geht als JSON an das Modell. Ein
    `McpToolError` wird dem Modell als Fehler gezeigt, statt den Aufruf zu
    sprengen - es soll seine Eingabe verbessern koennen.
    """

    name: str
    title: str
    description: str
    input_schema: dict
    handler: object
    #: Aendert es Daten? Dann sieht es ein Zugang „nur lesen" nicht.
    writes: bool = False
    module: str = "core"


class McpToolError(Exception):
    """Ein Fehler, den das Modell lesen und beheben kann - kein Absturz."""


#: Name -> Werkzeug, in der Reihenfolge der Anmeldung.
MCP_TOOLS: dict[str, McpTool] = {}


def register_mcp_tools(tools, *, module: str = "core") -> None:
    for tool in tools:
        if tool.name in MCP_TOOLS:
            raise RegistryError(
                f"Das MCP-Werkzeug {tool.name!r} ist schon von "
                f"{MCP_TOOLS[tool.name].module!r} belegt."
            )
        MCP_TOOLS[tool.name] = McpTool(**{**tool.__dict__, "module": module})


# --- Verbindungen ----------------------------------------------------------


@dataclass(frozen=True)
class ConnectionKind:
    """
    Eine Art Verbindung, die ein Modul unterstuetzt - etwa `nocodb` vom CRM.

    Der Core speichert die Verbindungen (`core.Connection`) und zeigt sie unter
    Einstellungen → Verbindungen; was eine Art ausmacht, sagt das Modul:

    - `label`, `fields[].label` sind Schluessel fuer `t()` im Browser.
    - `fields`: welche Felder der Dialog zeigt - `url` und `secret` sind
      Spalten der Verbindung, alles andere landet in `options`.
    - `test(connection) -> {"ok": bool, "detail": str, "extra": dict}` prueft
      gegen den Dienst; `extra` geht an den Browser (etwa die Basen von NocoDB)
      und darf deshalb nie das Geheimnis enthalten.
    - `in_use(connection) -> list[str]`: wer sie nutzt (Schluessel fuer `t()`),
      damit Loeschen nachfragen kann.
    - `fields[].type`: `url`, `secret`, `text`, `select` (mit `choices = [{"value", "label"}]`) oder
      `toggle` (ein Schalter, `True`/`False` in `options`). `fields[].when = {"auth": ["basic"]}`:
      das Feld gilt nur, wenn ein anderes Feld einen dieser Werte hat.
    - `clean(connection)`: nach dem Uebernehmen der Felder, vor dem Speichern - prueft, was nur
      die Art weiss; ein `ValueError` wird zu einer Meldung im Dialog (Core 1.3.6).
    - `fields[].open = {"path": "/settings/api", "label": "<t()-Schluessel>"}`: wo in der App
      hinter der Adresse das Feld entsteht (etwa der API-Schluessel). Der Dialog zeigt daneben
      einen Link, der die Stelle als Fenster oeffnet - `path` haengt an die eingetragene Adresse.

    **Mehrere Module duerfen dieselbe Art anmelden**, wenn ihre Felder gleich sind - etwa
    `frappe` von den Tickets (Helpdesk) und vom CRM (Frappe CRM): eine Verbindung fuer beide.
    Jede weitere Anmeldung kommt mit ihren eigenen Texten in `also`. Die Art gibt es, solange
    eines der Module an ist, gezeigt mit den Texten des ersten davon (`shown`); `in_use` fragt alle.

    Eine Verbindung ist **keine App**: ERPNext, Umami oder NocoDB stehen hinter Modulen, die
    nach ihrer Aufgabe heissen (Buchhaltung, Webseiten, CRM), und erscheinen nicht im App-Menü
    (`docs/roadmap/v1-3/anbieter.md`).
    """

    kind: str
    label: str
    fields: tuple
    test: object
    module: str = "core"
    in_use: object = None
    clean: object = None
    #: Weitere Anmeldungen derselben Art durch andere Module - je eine `ConnectionKind`.
    also: tuple = ()

    @property
    def registrations(self) -> tuple["ConnectionKind", ...]:
        return (self, *self.also)

    @property
    def modules(self) -> tuple[str, ...]:
        return tuple(k.module for k in self.registrations)

    def shown(self, is_enabled) -> "ConnectionKind | None":
        """Die Anmeldung, deren Texte man sieht: die des ersten Moduls, das an ist."""
        return next((k for k in self.registrations if k.module == "core" or is_enabled(k.module)), None)

    def users(self, connection) -> list[str]:
        """Wer die Verbindung nutzt - ueber alle Module, die die Art angemeldet haben."""
        found: list[str] = []
        for kind in self.registrations:
            if kind.in_use:
                found += [item for item in kind.in_use(connection) if item not in found]
        return found


CONNECTION_KINDS: dict[str, ConnectionKind] = {}


def _field_names(kind: ConnectionKind) -> tuple:
    return tuple((f.get("name"), f.get("type")) for f in kind.fields)


def _check_open(kind: ConnectionKind) -> None:
    """`open.path` ist ein Pfad in der App hinter der Adresse - nie eine eigene Adresse."""
    for field in kind.fields:
        target = field.get("open")
        if target is None:
            continue
        path = target.get("path") if isinstance(target, dict) else None
        if not isinstance(path, str) or not path.startswith("/") or path.startswith("//") or not target.get("label"):
            raise RegistryError(
                f"Verbindungsart {kind.kind!r}, Feld {field.get('name')!r}: open braucht label und einen "
                f"Pfad, der mit / beginnt (nicht //) - bekommen: {target!r}"
            )


def register_connection_kind(kind: ConnectionKind, *, module: str = "core") -> None:
    _check_open(kind)
    known = CONNECTION_KINDS.get(kind.kind)
    if known is None:
        CONNECTION_KINDS[kind.kind] = ConnectionKind(**{**kind.__dict__, "module": module, "also": ()})
        return
    if module in known.modules:
        raise RegistryError(f"Die Verbindungsart {kind.kind!r} ist von {module!r} schon angemeldet.")
    if _field_names(known) != _field_names(kind):
        raise RegistryError(
            f"Die Verbindungsart {kind.kind!r} ist schon von {known.module!r} belegt - mit anderen Feldern."
        )
    extra = ConnectionKind(**{**kind.__dict__, "module": module, "also": ()})
    CONNECTION_KINDS[kind.kind] = ConnectionKind(**{**known.__dict__, "also": (*known.also, extra)})


# --- Vorschlaege fuer MCP-Verbindungen -----------------------------------


@dataclass(frozen=True)
class McpSource:
    """
    Ein Modul schlaegt MCP-Verbindungen vor (Core 1.3.6) - etwa der Server, nachdem er eine App
    mit eigenem MCP-Server installiert hat.

    `suggest() -> list[dict]` liefert je Vorschlag `id` (eindeutig in der Quelle), `label`, `url`
    und wahlweise `auth` (`none`, `bearer`, `header`, `basic`), `header`, `user`, `secret`,
    `transport` (`http`, `sse`) und `allow_private`. Ein Vorschlag ist **nur ein Vorschlag**: der
    Admin uebernimmt ihn unter Einstellungen → Verbindungen → MCP-Server, und auch dann ist jedes
    Werkzeug aus, bis er es freigibt. `secret` bleibt am Server - der Browser sieht nur, dass es
    eines gibt. Scheitert die Quelle, fehlen nur ihre Vorschlaege.
    """

    name: str
    suggest: object
    module: str


MCP_SOURCES: dict[str, McpSource] = {}


def register_mcp_source(name: str, *, suggest, module: str) -> None:
    if name in MCP_SOURCES:
        raise RegistryError(f"Die MCP-Quelle {name!r} ist schon von {MCP_SOURCES[name].module!r} belegt.")
    MCP_SOURCES[name] = McpSource(name=name, suggest=suggest, module=module)


# --- Apps des Systems ------------------------------------------------------


@dataclass(frozen=True)
class AppSource:
    """
    Woher ein Modul Apps des Systems kennt - etwa Libre Workspace seine Server-Apps.

    `list(request) -> list[dict]` liefert je App `id` (eindeutig in der Quelle), `label`,
    `url` und wahlweise `description`, `icon` (Name aus `ICON_NAMES`), `image` (Adresse
    eines Logos), `in_window` (darf in einem Rahmen laufen) und `app_id` (welche App das ist,
    klein, etwa `n8n` - daran erkennt ein Modul „seine“ App auf dem Server, ohne die Quelle zu
    kennen). Der Core stellt `<name>.` vor die `id`. Scheitert die Quelle, fehlen nur ihre Apps (`platform/apps_api.py`).
    """

    name: str
    list: object
    module: str


APP_SOURCES: dict[str, AppSource] = {}


def register_app_source(name: str, *, list, module: str) -> None:
    if name in APP_SOURCES:
        raise RegistryError(f"Die App-Quelle {name!r} ist schon von {APP_SOURCES[name].module!r} belegt.")
    APP_SOURCES[name] = AppSource(name=name, list=list, module=module)


@dataclass(frozen=True)
class AppTemplate:
    """
    Eine App, die ein Modul auf dem Server installieren lassen kann - etwa n8n fuer Automationen.

    Eine Compose-Datei samt Adresse. Installieren tut sie ein `AppInstaller` (Libre Workspace);
    das Modul kennt ihn nicht, der Installer kennt das Modul nicht (`platform/app_templates.py`).

    - `id`: Kennung auf dem Server, klein (`activepieces`) - danach meldet die App-Quelle sie
      als `app_id`, und das Modul erkennt sie wieder.
    - `name`, `description`: wie sie auf dem Server heisst (Klartext, dort gibt es kein `t()`).
    - `compose`: Pfad der Compose-Datei. `__SECRET_<NAME>__` darin ersetzt der Core beim
      Installieren durch einen neuen Zufallswert (gleicher Name, gleicher Wert); `${DOMAIN}`
      setzt der Server beim Start.
    - `subdomain`, `port`: erreichbar unter `https://<subdomain>.<domain>`, weitergeleitet an
      `localhost:<port>`.
    - `ram_mb`, `disk_mb`: was sie braucht - der Installer warnt, wenn der Server es nicht hat.
    """

    id: str
    name: str
    compose: object
    subdomain: str
    port: int
    description: str = ""
    ram_mb: int = 0
    disk_mb: int = 0
    module: str = "core"


APP_TEMPLATES: dict[str, AppTemplate] = {}


def register_app_template(template: AppTemplate, *, module: str) -> None:
    if template.id in APP_TEMPLATES:
        raise RegistryError(f"Die App-Vorlage {template.id!r} ist schon von {APP_TEMPLATES[template.id].module!r} belegt.")
    APP_TEMPLATES[template.id] = replace(template, module=module)


@dataclass(frozen=True)
class AppInstaller:
    """
    Wer App-Vorlagen auf dem Server installiert - etwa Libre Workspace mit seiner Warteschlange.

    - `install(spec) -> dict`: `spec` hat `id`, `name`, `description`, `compose` (fertig, mit
      Geheimnissen), `subdomain`, `port`, `ram_mb`, `disk_mb`, `force` (trotz knapper Hardware).
      Gibt `{"task": …}` zurueck oder wirft `AppInstallError` mit einem Satz fuer Menschen.
    - `state(app_id) -> str`: `missing`, `installing`, `installed` oder `failed`.
    """

    name: str
    install: object
    state: object
    module: str


class AppInstallError(Exception):
    """Ein Grund, den man einem Menschen zeigen kann. `code` fuer die Oberflaeche (`hardware` …)."""

    def __init__(self, message: str, *, code: str = "", status: int = 409):
        super().__init__(message)
        self.code, self.status = code, status


APP_INSTALLERS: dict[str, AppInstaller] = {}


def register_app_installer(name: str, *, install, state, module: str) -> None:
    if name in APP_INSTALLERS:
        raise RegistryError(f"Der App-Installer {name!r} ist schon von {APP_INSTALLERS[name].module!r} belegt.")
    APP_INSTALLERS[name] = AppInstaller(name=name, install=install, state=state, module=module)


# --- Zeitplaene ------------------------------------------------------------


@dataclass(frozen=True)
class Schedule:
    """
    Eine Aufgabe, die ein Modul regelmaessig laufen laesst - etwa den Abgleich mit NocoDB.

    Gestartet wird sie vom Dienst `manage.py run_schedules` (`platform/schedules.py`),
    nicht von einem Seitenbesuch; sie laeuft also auch, wenn niemand die App offen hat.

    - `name` ist im ganzen System eindeutig, ueblich `<modul>.<aufgabe>`.
    - `label` ist ein Schluessel fuer `t()` im Browser (Einstellungen → Module).
    - `every`: Minuten zwischen zwei Laeufen - eine Zahl, oder eine Funktion, die sie
      liefert, wenn das Modul sie selbst einstellbar macht. `0` heisst: nicht nach
      Zeitplan, nur von Hand („Jetzt ausfuehren“).
    - `job()` erledigt die Arbeit. Was sie zurueckgibt (kurzer Text), steht als letztes
      Ergebnis in den Einstellungen; eine Ausnahme steht dort als Fehler.
    """

    name: str
    label: str
    every: object
    job: object
    module: str = "core"

    def interval_minutes(self) -> int:
        value = self.every() if callable(self.every) else self.every
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError):
            return 0


#: Name -> Aufgabe, in der Reihenfolge der Anmeldung.
SCHEDULES: dict[str, Schedule] = {}


def register_schedule(name: str, *, label: str, every, job, module: str = "core") -> None:
    if name in SCHEDULES:
        raise RegistryError(f"Die Aufgabe {name!r} ist schon von {SCHEDULES[name].module!r} belegt.")
    SCHEDULES[name] = Schedule(name=name, label=label, every=every, job=job, module=module)


# --- Rechte in Modulen -------------------------------------------------------


@dataclass(frozen=True)
class Right:
    """
    Ein Recht innerhalb eines Moduls - etwa „Rechnungen sehen“ in der Buchhaltung.

    Vergeben unter Einstellungen → Gruppen, je Gruppe und je Konto (`registry/rights.py`).
    Administratoren haben alle. Die Beschriftung kommt in der Oberflaeche aus den Texten des
    Moduls: `<modul>.rights.<rest>` (`erpnext.rights.invoices`), die Erklaerung aus `…Hint`.
    """

    name: str
    module: str


#: Name -> Recht, in der Reihenfolge der Anmeldung.
RIGHTS: dict[str, Right] = {}


def register_right(name: str, *, module: str) -> None:
    if not name.startswith(f"{module}.") or len(name) <= len(module) + 1:
        raise RegistryError(f"Ein Recht von {module!r} heisst '{module}.<name>', nicht {name!r}.")
    if name in RIGHTS:
        raise RegistryError(f"Das Recht {name!r} ist schon angemeldet.")
    RIGHTS[name] = Right(name=name, module=module)


# --- Ereignisse ----------------------------------------------------------------


@dataclass(frozen=True)
class Event:
    """
    Etwas, das in einem Modul geschieht und andere Programme wissen duerfen - „Lead angelegt“.

    Der Core schickt es als Webhook an jedes Abonnement, das es bestellt hat
    (`platform/events.py`, Einstellungen → Verbindungen → Webhooks).

    - `name` ist im ganzen System eindeutig: `<modul>.<sache>.<was>`, etwa `crm.lead.created`.
      Eine Erweiterung sendet unter dem Namen ihres Moduls.
    - `label` ist ein Schluessel fuer `t()` im Browser.
    - `example` zeigt, was in `data` steht - fuer die Liste der Ereignisse und fuer Vorlagen.
    """

    name: str
    label: str
    module: str
    example: dict


#: Name -> Ereignis, in der Reihenfolge der Anmeldung.
EVENTS: dict[str, Event] = {}


def register_event(name: str, *, label: str, module: str, example: dict | None = None) -> None:
    owner = module.split(".", 1)[0]
    parts = name.split(".")
    if len(parts) < 3 or parts[0] != owner or not all(p and p.replace("_", "").isalnum() and p.islower() for p in parts):
        raise RegistryError(f"Ein Ereignis von {module!r} heisst '{owner}.<sache>.<was>', nicht {name!r}.")
    if name in EVENTS:
        raise RegistryError(f"Das Ereignis {name!r} ist schon von {EVENTS[name].module!r} angemeldet.")
    EVENTS[name] = Event(name=name, label=label, module=module, example=dict(example or {}))



@dataclass(frozen=True)
class EventHandler:
    """
    Ein Modul, das Ereignisse im eigenen Prozess empfaengt - etwa die Regeln von Automationen.

    `handler(body)` bekommt denselben Rumpf wie ein Webhook (`id`, `event`, `at`, `data`), nach
    dem Commit und nur, solange das Modul an ist. Er soll schnell sein (eine Zeile in die eigene
    Warteschlange); Fehler werden protokolliert und halten das Speichern nicht auf.
    """

    handler: object
    module: str


EVENT_HANDLERS: list[EventHandler] = []


def register_event_handler(handler, *, module: str) -> None:
    EVENT_HANDLERS.append(EventHandler(handler=handler, module=module))


# --- Signale von Modulen und Erweiterungen -------------------------------------------


def connect_receiver(signal, receiver, *, module: str, dispatch_uid: str, cleanup: bool = False) -> None:
    """
    Einen Empfaenger an ein Django-Signal haengen, der nur laeuft, solange `module` eingeschaltet
    ist (`crm`, `tickets.nextcloud_deck`).

    `ready()` verbindet immer - Code bleibt geladen, auch wenn ein Modul oder eine Erweiterung
    aus ist. Fragte jeder Empfaenger selbst `is_enabled`, liefe einer, der es vergisst, trotz
    „aus“ weiter („aus heisst aus“, `docs/konzept/erweiterungen.md`). Darum verbinden Module und
    Erweiterungen nur hierueber; `test_receivers.py` prueft das.

    `cleanup=True` - die eine Ausnahme: der Empfaenger laeuft auch, wenn `module` aus ist, solange
    das Modul installiert ist (`state.is_installed`). Nur fuer Aufraeumen: er loescht Dateien oder
    Zeilen, die zu einer gerade endgueltig geloeschten Zeile von `module` gehoeren - sonst bliebe
    Geloeschtes auf der Platte liegen (Datenschutz). Er hat **keine Funktion und keine Wirkung nach
    aussen**: keine Mails, kein Netz, keine Ereignisse, keine Webhooks, nichts Neues anlegen.
    """
    from .state import is_enabled, is_installed

    def gated(sender, **kwargs):
        if is_enabled(module) or (cleanup and is_installed(module)):
            return receiver(sender, **kwargs)
        return None

    gated.__wrapped__ = receiver
    gated.module = module
    gated.cleanup = cleanup
    # `weak=False`: die Huelle lebt sonst nur in dieser Funktion und waere gleich wieder weg.
    signal.connect(gated, dispatch_uid=dispatch_uid, weak=False)


# --- Suche ueber alle Module (Core 1.3.8) -----------------------------------------------------------


@dataclass(frozen=True)
class SearchProvider:
    """
    Was ein Modul (oder eine Erweiterung) zur Suche in der Kopfzeile beitraegt (`platform/search.py`).

    `search(user, text, limit) -> [{"title": …, "kind": <schluessel fuer t()>, "href": "/pfad", "detail": …}]`
    liefert Treffer **nur aus dem, was das Konto lesen darf** - ueber denselben Weg wie `/api/db`:
    Zeilen aus `db_api.base_queryset` (prueft auch `Table.access` und `Table.read_right`), keine Werte
    aus Spalten, die `db_api.hidden_columns` ausblendet (`Table.read_rights`). `href` ist ein Pfad der
    App. Der Core ruft nur Anbieter eingeschalteter Module und Erweiterungen, die das Konto erreicht
    (`module_gate.module_usable`).

    `session_only=True`: nur fuer Anfragen aus der Sitzung im Browser, nie mit einem API-Schluessel - fuer
    Module, deren Router selbst `session_only` ist (etwa Mail); sonst waere die Suche ein zweiter Weg daran vorbei.
    """

    module: str
    search: object
    session_only: bool = False


SEARCH_PROVIDERS: dict[str, SearchProvider] = {}


def register_search(module: str, search, *, session_only: bool = False) -> None:
    if module in SEARCH_PROVIDERS:
        raise RegistryError(f"{module!r} hat schon eine Suche angemeldet.")
    SEARCH_PROVIDERS[module] = SearchProvider(module=module, search=search, session_only=bool(session_only))


# --- Demo-Daten (Core 1.3.7) -----------------------------------------------------------------------


@dataclass(frozen=True)
class DemoData:
    """
    Was ein Modul (oder eine Erweiterung) als Demo-Daten anlegt - fuer eine Demo-Instanz neben der
    produktiven (`platform/demo.py`). Jedes Modul legt **seine eigenen** Daten an; der Core ruft nur
    der Reihe nach, und nur auf einer Instanz, die ausdruecklich als Demo gestartet ist
    (`MODULSTACK_DEMO=1`).

    - `create(context)` legt an und gibt einen kurzen Satz zurueck (was entstand). `context` ist
      `platform.demo.DemoContext`: Konten, Unternehmen, fester Zufall je Modul, Zeitpunkt, Ergebnisse
      der Module davor. Zweimal hintereinander auf leerem Stand angelegt, entsteht derselbe Bestand.
    - `clear(context)` loescht vor dem Zuruecksetzen. Ohne: alle Zeilen aller Modelle der Django-App
      des Moduls (`crm`, Erweiterung `kundenportal.ki` -> `kundenportal_ki`).
    - `label` ist ein Schluessel fuer `t()` im Browser, `order` die Reihenfolge (klein zuerst),
      `after` Module, die vorher dran sind (das CRM vor den Tickets), wenn sie eingeschaltet sind.
    """

    module: str
    create: object
    clear: object = None
    label: str = ""
    order: int = 100
    after: tuple = ()


#: Modul -> Anbieter, in der Reihenfolge der Anmeldung.
DEMO_DATA: dict[str, DemoData] = {}


def register_demo_data(module: str, *, create, clear=None, label: str = "", order: int = 100, after=()) -> None:
    if module in DEMO_DATA:
        raise RegistryError(f"Das Modul {module!r} hat schon Demo-Daten angemeldet.")
    if not callable(create) or (clear is not None and not callable(clear)):
        raise RegistryError(f"Demo-Daten von {module!r}: `create` (und `clear`) sind Funktionen.")
    DEMO_DATA[module] = DemoData(module=module, create=create, clear=clear, label=label, order=int(order),
                                 after=tuple(after or ()))


def demo_data_in_order(is_enabled=None) -> list[DemoData]:
    """
    Die Anbieter in der Reihenfolge des Anlegens: nach `order`, dann so, dass jedes `after` vorher
    kommt. Mit `is_enabled` nur die eingeschalteten. Ein Kreis in `after` scheitert laut.
    """
    entries = [d for d in DEMO_DATA.values() if is_enabled is None or is_enabled(d.module)]
    entries.sort(key=lambda d: (d.order, d.module))
    names = {d.module for d in entries}
    done: list[DemoData] = []
    placed: set[str] = set()
    visiting: set[str] = set()
    by_name = {d.module: d for d in entries}

    def place(entry: DemoData) -> None:
        if entry.module in placed:
            return
        if entry.module in visiting:
            raise RegistryError(f"Demo-Daten: Kreis in `after` bei {entry.module!r}.")
        visiting.add(entry.module)
        for before in entry.after:
            if before in names:
                place(by_name[before])
        visiting.discard(entry.module)
        placed.add(entry.module)
        done.append(entry)

    for entry in entries:
        place(entry)
    return done


# --- Import aus CSV, Excel und vCard (Core 1.3.8) --------------------------------------------------


@dataclass(frozen=True)
class ImportField:
    """
    Ein Feld, dem eine Spalte der Datei zugeordnet werden kann.

    `label` ist ein Schluessel fuer `t()` im Browser; `aliases` sind Spaltennamen, die der Core beim
    Vorschlag der Zuordnung erkennt (klein, ohne Leer- und Sonderzeichen verglichen) - etwa
    `("firma", "company", "unternehmen")`.
    """

    key: str
    label: str
    required: bool = False
    aliases: tuple = ()


@dataclass(frozen=True)
class ImportTarget:
    """
    Was ein Modul importierbar macht (`platform/imports.py`, `/api/imports/<name>`).

    - `name`: `<modul>.<sache>` (`crm.organizations`), `label` ein Schluessel fuer `t()`.
    - `table`: die Tabelle, deren Recht gilt (`/api/db/<table>` schreiben) und deren Zusatzfelder
      (`x_…`) sich zuordnen lassen.
    - `prepare(values, user) -> dict`: eine Zeile pruefen (`{feld: text}` aus der Datei) und in die
      Form des Moduls bringen; `DataRuleError` ist ein Fehler dieser Zeile.
    - `find(prepared, user) -> {"id", "label"} | None`: die Dublette nach dem Schluessel des Moduls
      (Domain, E-Mail …) unter dem, was das Konto sieht - auch Zeilen derselben Datei, die schon
      angelegt sind.
    - `write(prepared, user, existing) -> {"id", "label", "action"}`: anlegen (`existing=None`) oder
      eine gefundene Zeile ergaenzen (`existing` = ihre Kennung; nur leere Felder fuellen). Ueber
      dieselben Pruefungen wie die API - `action` ist `created` oder `updated`.
    - `duplicate_key`: Schluessel fuer `t()`, der sagt, woran eine Dublette erkannt wird.
    - `session(user)`: auf Wunsch ein Kontextmanager um den ganzen Lauf - etwa ein Verzeichnis der
      vorhandenen Zeilen einmal laden statt je Zeile (`find`).
    """

    name: str
    module: str
    label: str
    table: str
    fields: tuple
    prepare: object
    find: object
    write: object
    duplicate_key: str = ""
    session: object = None


#: Name -> Ziel, in der Reihenfolge der Anmeldung.
IMPORTS: dict[str, ImportTarget] = {}


def register_import(target: ImportTarget) -> None:
    owner = target.module.split(".", 1)[0]
    if not target.name.startswith(f"{owner}."):
        raise RegistryError(f"Ein Import von {target.module!r} heisst '{owner}.<sache>', nicht {target.name!r}.")
    if target.name in IMPORTS:
        raise RegistryError(f"Den Import {target.name!r} hat schon {IMPORTS[target.name].module!r} angemeldet.")
    keys = [f.key for f in target.fields]
    if len(set(keys)) != len(keys) or any(k.startswith("x_") for k in keys):
        raise RegistryError(f"Import {target.name!r}: Felder eindeutig und ohne `x_` (das sind Zusatzfelder).")
    IMPORTS[target.name] = target


# --- Leistungstest mit grossen Daten (Core 1.3.8) -------------------------------------------------


@dataclass(frozen=True)
class LoadCheck:
    """
    Ein Messpunkt fuer `manage.py leistungstest` (`platform/load_test.py`): eine Anfrage, die bei
    grossen Bestaenden schnell bleiben soll - die Liste, ein Filter, eine Auswertung.

    - `name`: `<modul>.<sache>` (`crm.organizations.list`), `label` ein kurzer Satz fuer die Tabelle.
    - `path`: Pfad mit Abfrage (`/api/db/crm_organizations?order=name&limit=500`) oder eine Funktion
      `path(context) -> str | None` (`context` ist der `DemoContext` des Laufs) - etwa fuer die
      Kennung einer Zeile; `None` laesst den Punkt aus.
    - `method`/`body`: fuer POST (`body` ein dict oder eine Funktion wie `path`).
    - `max_ms`, `max_queries`: die Grenzen des Moduls; `--grenzen` kann sie je Name ueberschreiben.
    - `user`: wer fragt - eine Funktion `user(context) -> Konto | None` (Kunden-Portal 0.6: ein
      Portal-Zugang); ohne Angabe der Administrator des Laufs, `None` laesst den Punkt aus.
    """

    module: str
    name: str
    path: object
    label: str = ""
    method: str = "GET"
    body: object = None
    max_ms: int = 1000
    max_queries: int = 30
    user: object = None


#: In der Reihenfolge der Anmeldung.
LOAD_CHECKS: list[LoadCheck] = []


def register_load_check(module: str, name: str, *, path, label: str = "", method: str = "GET", body=None,
                        max_ms: int = 1000, max_queries: int = 30, user=None) -> None:
    owner = module.split(".", 1)[0]
    if not name.startswith(f"{owner}."):
        raise RegistryError(f"Ein Messpunkt von {module!r} heisst '{owner}.<sache>', nicht {name!r}.")
    if any(c.name == name for c in LOAD_CHECKS):
        raise RegistryError(f"Den Messpunkt {name!r} gibt es schon.")
    if not (isinstance(path, str) and path.startswith("/api/")) and not callable(path):
        raise RegistryError(f"Messpunkt {name!r}: `path` ist ein Pfad unter /api/ oder eine Funktion.")
    if user is not None and not callable(user):
        raise RegistryError(f"Messpunkt {name!r}: `user` ist eine Funktion `user(context)`.")
    LOAD_CHECKS.append(LoadCheck(module=module, name=name, path=path, label=label, method=method.upper(),
                                 body=body, max_ms=int(max_ms), max_queries=int(max_queries), user=user))


# --- Uebungsmodus und Onboarding (Core 1.3.8, docs/roadmap/v1-3-8/onboarding.md) -------------------

@dataclass(frozen=True)
class PracticePath:
    """
    Ein Pfad unter `/api/`, auf dem man im Uebungsmodus schreiben darf (`platform/practice.py`): die Anfrage
    laeuft wie sonst, am Ende wird alles zurueckgerollt. Nur Pfade, die **nur in die Datenbank** schreiben -
    keine Dateien, keine Server-Auftraege; was nach aussen ginge (Ereignisse, HTTP, Mail), haelt der Core an.
    `/api/db/` (die Tabellen) ist immer dabei.

    Ohne `{…}` gilt der Pfad als Anfang (`/api/crm/duplicates/`); mit Platzhaltern genau dieser eine Weg, ein
    Platzhalter steht fuer einen Teil ohne `/` (`/api/tickets/{id}/comments`).
    """

    prefix: str
    module: str

    def matches(self, path: str) -> bool:
        if "{" not in self.prefix:
            return path.startswith(self.prefix)
        return _practice_pattern(self.prefix).fullmatch(path.rstrip("/")) is not None


@functools.lru_cache(maxsize=None)
def _practice_pattern(prefix: str):
    import re

    parts = re.split(r"\{[a-z_]+\}", prefix.rstrip("/"))
    return re.compile("[^/]+".join(re.escape(part) for part in parts))


#: In der Reihenfolge der Anmeldung.
PRACTICE_PATHS: list[PracticePath] = [PracticePath("/api/db/", "core")]


def register_practice(prefix: str, *, module: str) -> None:
    import re

    if not (isinstance(prefix, str) and prefix.startswith("/api/") and len(prefix) > len("/api/")):
        raise RegistryError(f"Uebungsmodus von {module!r}: ein Pfad unter /api/, nicht {prefix!r}.")
    if re.sub(r"\{[a-z_]+\}", "", prefix).count("{") or "}" in re.sub(r"\{[a-z_]+\}", "", prefix):
        raise RegistryError(f"Uebungsmodus von {module!r}: Platzhalter heissen {{name}}, nicht {prefix!r}.")
    if any(p.prefix == prefix for p in PRACTICE_PATHS):
        raise RegistryError(f"Den Pfad {prefix!r} gibt es im Uebungsmodus schon.")
    PRACTICE_PATHS.append(PracticePath(prefix, module))


@dataclass(frozen=True)
class OnboardingCheck:
    """
    Woran ein Schritt des Onboardings als erledigt gilt, auch ohne dass der Benutzer ihn eben getan hat - etwa
    „Mail-Konto verknuepft“, das vor dem Onboarding schon da war. `check(user) -> bool`, schnell und ohne Netz.

    `who() -> Kennungen der Konten` (optional): dieselbe Frage fuer alle Konten auf einmal - fuer den Fortschritt im
    Team, den ein Administrator sieht. Ohne zaehlt dort nur, was Konten selbst abgehakt haben.
    """

    step: str
    module: str
    check: object
    who: object = None


#: Schritt -> Pruefung.
ONBOARDING_CHECKS: dict[str, OnboardingCheck] = {}


def register_onboarding_check(step: str, check, *, module: str, who=None) -> None:
    if not (isinstance(step, str) and step.startswith(f"{module}.")) or len(step) > 120:
        raise RegistryError(f"Ein Schritt von {module!r} heisst '{module}.<schritt>', nicht {step!r}.")
    if not callable(check) or (who is not None and not callable(who)):
        raise RegistryError(f"Schritt {step!r}: `check` ist eine Funktion `check(user)`, `who` eine ohne Argumente.")
    if step in ONBOARDING_CHECKS:
        raise RegistryError(f"Den Schritt {step!r} gibt es schon.")
    ONBOARDING_CHECKS[step] = OnboardingCheck(step, module, check, who)


def complete_onboarding_step(user, step: str) -> None:
    """
    Ein Modul meldet nach dem **echten** Speichern: dieser Schritt ist erledigt (`crm.kunde-anlegen`). Im
    Uebungsmodus gilt er als geuebt - gemerkt wird das erst nach dem Zurueckrollen. Ist das Onboarding
    (`core.onboarding`) aus, geschieht nichts.
    """
    from core.backend.platform import practice

    practice.complete(user, step)


# --- Aufbewahrungsfristen (Core 1.3.8) ----------------------------------------------------------------

@dataclass(frozen=True)
class Retention:
    """
    Eine Tabelle mit Frist: was laenger als `days` Tage (nach dem Datumsfeld `field`) zurueckliegt, loescht der
    Zeitplan `core.retention` (`platform/retention.py`) - endgueltig, mit Eintrag im Protokoll. Ein Administrator
    aendert die Frist unter Einstellungen → Daten → Aufbewahrung (auch „nie“). `label` ist ein Textschluessel,
    `filter` grenzt die Zeilen ein (etwa nur erledigte Laeufe).
    """

    name: str
    module: str
    model: object
    field: str
    days: int
    label: str
    filter: tuple = ()


#: Name (`ki.conversations`) -> Frist.
RETENTIONS: dict[str, Retention] = {}


def register_retention(name: str, *, model, field: str, days: int, label: str, module: str, filter=None) -> None:
    if not (isinstance(name, str) and name.startswith(f"{module}.")) or len(name) > 80:
        raise RegistryError(f"Eine Frist von {module!r} heisst '{module}.<sache>', nicht {name!r}.")
    if name in RETENTIONS:
        raise RegistryError(f"Die Frist {name!r} gibt es schon.")
    if not isinstance(days, int) or days < 1:
        raise RegistryError(f"Frist {name!r}: `days` ist eine ganze Zahl ab 1.")
    try:
        model._meta.get_field(field)
    except Exception as exc:  # noqa: BLE001 - FieldDoesNotExist und Unsinn gleich behandeln
        raise RegistryError(f"Frist {name!r}: {model.__name__} hat kein Feld {field!r}.") from exc
    RETENTIONS[name] = Retention(name, module, model, field, days, label, tuple(sorted((filter or {}).items())))


# --- Dienste mit langer Laufzeit (Core 1.3.8) ------------------------------------------------------------

@dataclass(frozen=True)
class Service:
    """
    Ein Dienst, der eine Verbindung haelt (etwa IMAP `IDLE` im Modul Mail) - anders als ein Zeitplan laeuft er
    durch. `run(stop)` arbeitet, bis `stop` (ein `threading.Event`) gesetzt ist, und kehrt dann zurueck; er prueft
    `stop` oft (`stop.wait(sekunden)` statt `sleep`). Der Prozess der Zeitplaene betreut ihn
    (`platform/services.py`): startet ihn, wenn das Modul an ist, haelt ihn an, wenn es aus ist, und startet ihn
    nach einem Absturz mit wachsender Pause neu.
    """

    name: str
    module: str
    run: object
    label: str = ""


#: Name -> Dienst.
SERVICES: dict[str, Service] = {}


def register_service(name: str, run, *, label: str = "", module: str) -> None:
    if not (isinstance(name, str) and name.startswith(f"{module}.")) or len(name) > 80:
        raise RegistryError(f"Ein Dienst von {module!r} heisst '{module}.<sache>', nicht {name!r}.")
    if name in SERVICES:
        raise RegistryError(f"Den Dienst {name!r} gibt es schon.")
    if not callable(run):
        raise RegistryError(f"Dienst {name!r}: `run` ist eine Funktion `run(stop)`.")
    SERVICES[name] = Service(name, module, run, label)


# --- Blöcke des Blockeditors (Core 1.3.11) ---------------------------------------------------------


@dataclass(frozen=True)
class BlockKind:
    """
    Ein Block, den ein Modul fuer den Blockeditor anmeldet - etwa `learn.quiz`. Der Core prueft das
    Dokument (`platform/blockdoc.py`); was in `attrs` eines Modulblocks stehen darf, sagt das Modul:

    - `check(attrs) -> attrs` gibt die bereinigten `attrs` zurueck oder wirft `DataRuleError`.
    - `text`: hat der Block Text (Abschnitte mit Marken)?
    - `media`: Schluessel in `attrs`, die Kennungen von Medien tragen - sie kommen in
      `blockdoc.media_ids`, damit das Modul beim Speichern jede prueft.

    Ist das Modul aus, gilt der Block als unbekannt: er bleibt unveraendert im Dokument.
    """

    type: str
    module: str
    check: object
    text: bool = False
    media: tuple = ()


#: Art -> Block.
BLOCKS: dict[str, BlockKind] = {}


def register_block(type: str, *, module: str, check, text: bool = False, media=()) -> None:
    if not (isinstance(type, str) and type.startswith(f"{module}.")) or len(type) > 64:
        raise RegistryError(f"Ein Block von {module!r} heisst '{module}.<name>', nicht {type!r}.")
    if type in BLOCKS:
        raise RegistryError(f"Den Block {type!r} gibt es schon.")
    if not callable(check):
        raise RegistryError(f"Block {type!r}: `check` ist eine Funktion `check(attrs) -> attrs`.")
    BLOCKS[type] = BlockKind(type, module, check, bool(text), tuple(media))


# --- Medien im Core (Core 1.3.11) ----------------------------------------------------------------


@dataclass(frozen=True)
class MediaAccess:
    """
    Wer die Medien eines Moduls lesen und schreiben darf (`platform/media.py`, `docs/roadmap/v1-3-11/medien.md`).

    - `read(user, place) -> bool`, `write(user, place) -> bool` - `place` ist ein Ort des Moduls
      (`learn.lesson:42`). Der Core fragt vorher `module_gate.module_usable`; eine Ausnahme zaehlt als „nein“.
    - `model`, `place_of(row) -> place`: geht eine Zeile von `model` endgueltig (nicht in den Papierkorb), gehen die
      Medien ihres Orts mit - auf jedem Weg des Loeschens, auch bei abgeschaltetem Modul (`connect_receiver(cleanup=True)`).
    """

    module: str
    read: object
    write: object
    model: object = None
    place_of: object = None


#: Modul (oder Erweiterung) -> Zugriff.
MEDIA_ACCESS: dict[str, MediaAccess] = {}


def register_media_access(module: str, *, read, write, model=None, place_of=None) -> None:
    from django.conf import settings

    if not isinstance(module, str) or not module or len(module) > 64:
        raise RegistryError(f"Medien: {module!r} ist kein Name eines Moduls.")
    # Der Core selbst nur auf der Pruefseite der Entwicklung - `module_usable` ist fuer `core` immer wahr, im Betrieb
    # waere das eine Ablage fuer jedes Konto.
    if module == "core" and not settings.DEBUG:
        raise RegistryError("Medien fuer `core` gibt es nur in der Entwicklung.")
    if module in MEDIA_ACCESS:
        raise RegistryError(f"Medien fuer {module!r} sind schon angemeldet.")
    if not (callable(read) and callable(write)):
        raise RegistryError(f"Medien von {module!r}: `read` und `write` sind Funktionen `(user, place) -> bool`.")
    if (model is None) != (place_of is None) or (place_of is not None and not callable(place_of)):
        raise RegistryError(f"Medien von {module!r}: `model` und `place_of(row) -> place` nur zusammen.")
    MEDIA_ACCESS[module] = MediaAccess(module, read, write, model, place_of)
    # Je Modul ein Beitrag zur Sicherung - so greift ihr Filter je Modul (`platform/media.MediaBackup`).
    from core.backend.platform.media import MediaBackup

    register_backup(MediaBackup(module), module=module)
    if model is not None:
        from django.db.models.signals import post_delete

        def drop(sender, instance, **kwargs):
            if sender is model:
                from core.backend.platform import media

                media.drop(place_of(instance))

        connect_receiver(post_delete, drop, module=module, dispatch_uid=f"core.media.drop.{module}", cleanup=True)
