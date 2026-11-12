"""
Welche Module laufen - gelesen aus dem Produkt, nicht aus einer Liste im Code.

Ein Produkt ist eine Zusammenstellung: `products/<name>/product.json` nennt die
Module, mit denen es ausgeliefert wird, jedes Modul beschreibt sich in
`modules/<name>/module.json`. Was danach installiert, deinstalliert oder
abgeschaltet wurde, steht in `DATA_DIR/modules.json` (`state.py`) und geht dem
Produkt vor. Hier wird das gelesen und geprueft, **bevor** Django startet -
`settings.py` haengt das Ergebnis an `INSTALLED_APPS`.

Fehlt ein Modul, passt die Core-Version nicht oder fehlt eine Abhaengigkeit,
startet die App nicht und nennt den Grund. Ein halb gestarteter Server, dem ein
Modul still fehlt, waere schlimmer: die Seitenleiste zeigte es, und jede Anfrage
liefe ins Leere.

Diese Datei braucht kein Django. Sie laeuft, waehrend `settings.py` geladen wird,
also bevor es eine App-Registry gibt - und ist deshalb ohne Datenbank pruefbar.
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from core.backend.registry.state import StateError, effective_modules, read_state, state_path

#: Die Repo-Wurzel: `core/backend/registry/activation.py` liegt drei Ebenen tiefer.
REPO_ROOT = Path(__file__).resolve().parents[3]


#: Die Arten von Modulen - siehe `ModuleSpec.kind`.
KINDS = ("app", "system")
STAGES = ("release", "beta", "alpha")
ACCESS_LEVELS = ("all", "admin")

#: Gross genug fuer jede Kennung, die heute vorkommt, und ein gueltiger
#: Python-Paketname - der Ordnername ist zugleich Teil des Importpfads. Ab zwei Zeichen (`ki`).
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,30}[a-z0-9]$")


class ActivationError(RuntimeError):
    """Das Produkt laesst sich so nicht starten. Die Meldung sagt, warum."""


@dataclass(frozen=True)
class ModuleSpec:
    """Was `module.json` ueber ein Modul sagt - nur die Felder, die der Start braucht."""

    name: str
    version: str
    requires_core: str
    depends_on: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    extension_points: tuple[str, ...] = ()
    public_api: tuple[str, ...] = ()
    label: str = ""
    #: Der Name auf Englisch (`label_en` in `module.json`); leer: der deutsche gilt auch dort.
    label_en: str = ""
    #: npm-Pakete, die das Modul benutzt. Mitgebracht werden sie nicht - der
    #: Core muss sie in `package.json` schon haben (wie Python-Pakete auch).
    npm_dependencies: tuple[str, ...] = ()
    #: Python-Pakete, die das Modul benutzt (Core 1.3.8) - wie die npm-Pakete nicht mitgebracht: der Server muss
    #: sie haben (`core/backend/requirements.txt`), sonst lehnt der Installer das Modul ab.
    python_dependencies: tuple[str, ...] = ()
    #: `app` erscheint im App-Menue; `system` ist ein Teil der Huelle (etwa das
    #: Dashboard im Steckplatz `home`) und erscheint dort nicht.
    kind: str = "app"
    #: `release`, `beta` oder `alpha` - solange die Version nicht abgeschlossen ist. Der Store zeigt
    #: dann „Beta“ bzw. „Alpha“; die Doku nennt dasselbe („Aktuelle Version: v0.1.2 (Beta)“).
    stage: str = "release"
    #: Die hoechste Core-Version, auf der es getestet wurde (`"1.7.0"`) - leer: unbekannt. Weich:
    #: laeuft ein neuerer Core, zeigen Info und Store „nicht getestet mit …“ (Einzel-Updates, Core 1.3.2).
    tested_core: str = ""
    #: Wer das Modul ohne Eintrag in der Freigabe sieht: `all` oder `admin` (nur Administratoren,
    #: etwa der Server). Einstellungen → Module kann es auf alle oder Gruppen erweitern.
    access: str = "all"

    @property
    def app(self) -> str:
        """Der Eintrag fuer `INSTALLED_APPS`."""
        return f"modules.{self.name}.backend"


#: Kennung des Core - auch das „Modul“ seiner Erweiterungen (`core.<name>`).
CORE = "core"


def extensions_dir(module: str, root: Path = REPO_ROOT) -> Path:
    """Wo die Erweiterungen eines Moduls liegen - beim Core in `core/extensions/`."""
    return root / "core" / "extensions" if module == CORE else root / "modules" / module / "extensions"


def is_core_extension(name: str) -> bool:
    """Nennt `depends_on` eine Erweiterung des Core (`core.webhooks`) statt eines Moduls?"""
    return name.startswith(CORE + ".")


def core_extension_ids(root: Path = REPO_ROOT) -> frozenset[str]:
    """
    Die Erweiterungen, die der Core mitbringt (`core/extensions/<name>/`), als `core.<name>`.

    Ein Modul oder eine Erweiterung kann eine davon in `depends_on` nennen - etwa
    `automationen.n8n` die Webhooks (`core.webhooks`). Da ist sie, wenn ihr Ordner da ist;
    ob sie an ist, entscheidet `state.is_enabled` zur Laufzeit.
    """
    folder = extensions_dir(CORE, root)
    if not folder.is_dir():
        return frozenset()
    return frozenset(f"{CORE}.{path.parent.name}" for path in folder.glob("*/extension.json"))


@dataclass(frozen=True)
class ExtensionSpec:
    """
    Was `extension.json` ueber eine Erweiterung sagt.

    Eine Erweiterung liegt im Ordner ihres Moduls
    (`modules/<modul>/extensions/<name>/`) und hat eine eigene Version. Sie
    kommt im Paket ihres Moduls und mit jedem Update; geschaltet wird sie
    einzeln, in den Einstellungen des Moduls (`docs/konzept/erweiterungen.md`).

    Der Core hat Erweiterungen nach demselben Muster: `core/extensions/<name>/`, `module` ist
    `core`, Kennung `core.<name>` (docs/roadmap/v1-3-2/core-und-websuite.md). Sie kommen mit dem
    Core; ihr „Modul“ ist der Core, `requires_module` prueft gegen seine Version.

    Ebenso das Produkt: `products/<produkt>/extensions/<name>/`, `module` ist der Name des
    Produkts, Kennung `<produkt>.<name>`. Sie gehoeren fest zum Produkt (nicht schaltbar) und
    laden zuletzt; `requires_module` prueft gegen die Version des Produkts.
    """

    module: str
    name: str
    version: str
    requires_core: str
    #: Welche Versionen ihres Moduls sie braucht, z. B. `>=0.1,<1.0`. Leer: jede.
    requires_module: str = ""
    #: Weitere Module, die sie braucht (`kundenportal.projekte` braucht `projekte`). Fehlt eines,
    #: wird sie nicht geladen; ist eines aus, ruht sie. Das Modul selbst braucht sie dann nicht.
    depends_on: tuple[str, ...] = ()
    label: str = ""
    permissions: tuple[str, ...] = ()
    npm_dependencies: tuple[str, ...] = ()
    python_dependencies: tuple[str, ...] = ()
    #: Hat sie eine Django-App (`backend/apps.py`)? Sonst nur Frontend.
    has_backend: bool = False
    #: Getestet mit Core bzw. Modul in dieser Version - wie `ModuleSpec.tested_core`.
    tested_core: str = ""
    tested_module: str = ""
    #: Wem sie gehoert: `module`, `core` oder `product` - davon haengen Ordner und App ab.
    scope: str = "module"
    #: Nur auf einer Demo-Instanz (`"demo_only": true`, `MODULSTACK_DEMO=1`): sonst aus und in
    #: den Einstellungen unsichtbar (`state.is_enabled`, `state.listed_extensions`) - etwa
    #: Beispiel-Widgets mit erfundenen Zahlen (Core 1.3.8).
    demo_only: bool = False
    #: Vorab-Funktion (`"preview": true`, entschieden 7.11.2026): nur mit Business-Edition sichtbar und von Haus
    #: aus aus - ein Administrator schaltet sie im Modul ein (`state.preview_off`). Community bekommt sie, wenn die
    #: Markierung weg ist.
    preview: bool = False

    @property
    def id(self) -> str:
        """`dashboard.zitat` - so heisst sie in `modules.json`, im Gate und vorn."""
        return f"{self.module}.{self.name}"

    @property
    def app(self) -> str:
        if self.scope == "core":
            return f"core.extensions.{self.name}.backend"
        if self.scope == "product":
            return f"products.{self.module}.extensions.{self.name}.backend"
        return f"modules.{self.module}.extensions.{self.name}.backend"

    @property
    def app_label(self) -> str:
        """Das Django-Label - daran haengen Tabellen (`<modul>_<name>_…`) und Migrationen."""
        return f"{self.module}_{self.name}"


@dataclass(frozen=True)
class Product:
    name: str
    modules: tuple[ModuleSpec, ...] = field(default_factory=tuple)
    extensions: tuple[ExtensionSpec, ...] = ()
    #: Der Anzeigename aus `product.json`, z. B. „modulstack.app".
    label: str = ""
    #: Die eigene Version des Produkts (`version` in `product.json`) - getrennt von der des Core
    #: (Core und WebSuite trennen, 23.10.2026). Leer: das Produkt zählt nicht selbst.
    version: str = ""
    #: `release`, `beta` oder `alpha` - wie bei Modulen.
    stage: str = "release"
    #: Die Webseite des Produkts (`homepage`, nur `https://`) - unter Über an Name und Version.
    homepage: str = ""
    #: Vorgaben fuer die Anmeldung ueber einen OIDC-Anbieter (`oidc` in `product.json`): `name`
    #: (in den Texten `{oidc}`, etwa „Libre Workspace“), `scopes`, `admin_group`. Die Umgebung
    #: (`MODULSTACK_OIDC_*`) geht vor. Leer: allgemeine Werte des Core.
    oidc: dict = field(default_factory=dict)
    #: Rechtliches des Produkts (`legal` in `product.json`): `source_url` (Quellcode, AGPL § 13) und
    #: die Pfade zu `terms`, `trademarks`, `commercial` (relativ zur Wurzel). Ohne Angabe: nur die
    #: AGPL und `COPYRIGHT.md` des Core.
    legal: dict = field(default_factory=dict)
    #: Der Lizenzserver des Herstellers (`license_url`, nur `https://`, etwa `https://…/api/lizenzen`) - die
    #: Vorgabe fuer `MODULSTACK_LICENSE_URL`. Leer: Schluessel werden nur offline geprueft.
    license_url: str = ""
    #: Beim Start abgeschaltet (aus `modules.json`). Zur Laufzeit fragt man
    #: `state.is_enabled()` - das hier ist nur der Stand beim Start.
    disabled: frozenset[str] = frozenset()
    #: Module, ohne die das Produkt keins ist (`required` in `product.json`) -
    #: etwa der Desktop. Sie lassen sich nicht deinstallieren.
    required: frozenset[str] = frozenset()
    #: Was das Produkt ausliefert: die Liste `modules` in `product.json` - der Code liegt im Baum und
    #: kommt mit dem Release (Core 1.3.9, ein Repository). Ein Paket mit einem dieser Namen lehnt der
    #: Installer ab; was der Store dazu installiert, steht nicht hier.
    shipped: frozenset[str] = frozenset()

    def spec(self, name: str) -> ModuleSpec | None:
        return next((m for m in self.modules if m.name == name), None)

    @property
    def apps(self) -> list[str]:
        """
        Fuer `INSTALLED_APPS`: die Erweiterungen des Core, die Module, ihre Erweiterungen - und
        zuletzt die des Produkts, die alles Uebrige einrichten.
        """
        with_backend = [e for e in self.extensions if e.has_backend]
        return ([e.app for e in with_backend if e.scope == "core"] + [m.app for m in self.modules]
                + [e.app for e in with_backend if e.scope == "module"]
                + [e.app for e in with_backend if e.scope == "product"])

    def extension(self, ext_id: str) -> ExtensionSpec | None:
        return next((e for e in self.extensions if e.id == ext_id), None)


# --- Versionen -------------------------------------------------------------

#: `1.2.3`, auch `1.2` - und mit Stufe `1.2.3-beta.4` (Einzel-Updates, Core 1.3.2). Der Core hat fuer
#: Sicherheitsupdates eine vierte Stelle (`1.3.2.1`, Wartungslinien): `>=1.3,<1.4` gilt auch dafuer.
VERSION = re.compile(r"(\d+(?:\.\d+){0,3})(?:-(alpha|beta)\.(\d+))?")


def parse_version(text: str) -> tuple[int, ...]:
    """
    `0.7.0` -> `(0, 7, 0, 0)`, `1.3.2.1` -> `(1, 3, 2, 1)`. Fehlende Stellen zaehlen als 0. Eine Stufe (`0.7.0-beta.2`) ist
    erlaubt und zaehlt hier nicht: fuer `requires_core` ist eine Beta von 0.7.0 schon 0.7.0.
    """
    match = VERSION.fullmatch(text.strip())
    if not match:
        raise ActivationError(f"{text!r} ist keine Version der Form 1.2.3 (oder 1.2.3-beta.4).")
    parts = [int(p) for p in match.group(1).split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def version_key(text: str) -> tuple[int, ...]:
    """
    Zum Sortieren mit Stufe: `0.7.0-alpha.1` < `0.7.0-beta.1` < `0.7.0-beta.2` < `0.7.0`.
    Dieselbe Reihenfolge wie die Tags des Core (`platform/channels.py`).
    """
    match = VERSION.fullmatch(text.strip())
    if not match:
        raise ActivationError(f"{text!r} ist keine Version der Form 1.2.3 (oder 1.2.3-beta.4).")
    stage = match.group(2) or "release"
    return (*parse_version(text), ("alpha", "beta", "release").index(stage), int(match.group(3) or 0))


_COMPARE = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "==": lambda a, b: a == b,
}


def satisfies(version: str, spec: str) -> bool:
    """
    `satisfies("0.7.0", ">=0.7,<1.0")` - kommagetrennte Bedingungen, alle muessen gelten.

    Bewusst nur die Operatoren, die ein `requires_core` braucht. `^` und `~`
    aus npm wuerden hier zwei Lesarten derselben Zeile erlauben.
    """
    have = parse_version(version)
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(>=|<=|==|>|<)\s*(\S+)", part)
        if not match:
            raise ActivationError(
                f"Die Bedingung {part!r} versteht der Core nicht - erlaubt sind >=, <=, >, <, ==."
            )
        op, want = match.groups()
        if not _COMPARE[op](have, parse_version(want)):
            return False
    return True


# --- Lesen -----------------------------------------------------------------

def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _read_json(path: Path, what: str, root: Path = REPO_ROOT) -> dict:
    if not path.is_file():
        raise ActivationError(f"{what} fehlt: {_rel(path, root)}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ActivationError(f"{what} ist kein gueltiges JSON ({path.name}): {exc}") from exc
    if not isinstance(data, dict):
        raise ActivationError(f"{what} muss ein Objekt sein: {_rel(path, root)}")
    return data


def _names(data: dict, key: str, where: str) -> tuple[str, ...]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ActivationError(f"{where}: {key!r} muss eine Liste von Namen sein.")
    return tuple(value)


def core_homepage(root: Path = REPO_ROOT) -> str:
    """Die Webseite des Core (`homepage` in `core/core.json`) - nur `https://`, sonst leer."""
    value = _read_json(root / "core" / "core.json", "Die Core-Beschreibung", root).get("homepage", "")
    return value if isinstance(value, str) and value.startswith("https://") else ""


def core_version(root: Path = REPO_ROOT) -> str:
    data = _read_json(root / "core" / "core.json", "Die Core-Beschreibung", root)
    version = data.get("version")
    if not isinstance(version, str):
        raise ActivationError("core/core.json nennt keine Version.")
    parse_version(version)
    return version


def check_name(name: str) -> None:
    if not isinstance(name, str) or not NAME_PATTERN.match(name):
        raise ActivationError(
            f"{name!r} ist kein gueltiger Modulname - Kleinbuchstaben, Ziffern und _, "
            "weil der Name zugleich Teil des Python-Importpfads ist."
        )


def _tested(data: dict, key: str, where: str) -> str:
    """`tested_core`/`tested_module`: leer oder eine Version der Form 1.2.3."""
    value = data.get(key, "")
    if value in ("", None):
        return ""
    if not isinstance(value, str):
        raise ActivationError(f"{where}: {key!r} muss eine Version wie '1.7.0' sein.")
    try:
        parse_version(value)
    except ActivationError as exc:
        raise ActivationError(f"{where}: {key!r}: {exc}") from exc
    return value.strip()


def untested(running: str, tested: str) -> bool:
    """Laeuft eine neuere Version, als getestet wurde? Ohne Angabe: nein (unbekannt ist kein Alarm)."""
    if not tested:
        return False
    try:
        return parse_version(running.split("-")[0]) > parse_version(tested)
    except ActivationError:
        return False


def parse_module(data: dict, where: str, name: str | None = None) -> ModuleSpec:
    """
    Eine `module.json` pruefen - aus dem Ordner (`read_module`) oder aus einem
    Paket, das installiert werden soll (`installer/manifest.py`). Eine Regel
    fuer beide: was sich installieren laesst, muss danach auch starten.
    """
    if name is None:
        name = data.get("name")
        check_name(name)
    elif data.get("name") != name:
        raise ActivationError(f"{where}: 'name' muss {name!r} lauten, wie der Ordner.")
    for key in ("version", "requires_core"):
        if not isinstance(data.get(key), str):
            raise ActivationError(f"{where}: {key!r} fehlt.")
    parse_version(data["version"])
    satisfies("0.0.0", data["requires_core"])  # nur die Form - wirft bei Unsinn
    kind = data.get("kind", "app")
    if kind not in KINDS:
        raise ActivationError(f"{where}: 'kind' muss {' oder '.join(map(repr, KINDS))} sein.")
    stage = data.get("stage", "release")
    if stage not in STAGES:
        raise ActivationError(f"{where}: 'stage' muss {' oder '.join(map(repr, STAGES))} sein.")
    access = data.get("access", "all")
    if access not in ACCESS_LEVELS:
        raise ActivationError(f"{where}: 'access' muss {' oder '.join(map(repr, ACCESS_LEVELS))} sein.")
    return ModuleSpec(
        name=name,
        version=data["version"],
        requires_core=data["requires_core"],
        depends_on=_names(data, "depends_on", where),
        permissions=_names(data, "permissions", where),
        extension_points=_names(data, "extension_points", where),
        public_api=_names(data, "public_api", where),
        label=str(data.get("label", "")),
        label_en=str(data.get("label_en", "")),
        npm_dependencies=_names(data, "npm_dependencies", where),
        python_dependencies=_names(data, "python_dependencies", where),
        kind=kind,
        stage=stage,
        access=access,
        tested_core=_tested(data, "tested_core", where),
    )


def read_module(name: str, root: Path = REPO_ROOT) -> ModuleSpec:
    check_name(name)
    data = _read_json(root / "modules" / name / "module.json", f"Die Beschreibung von {name!r}", root)
    return parse_module(data, f"modules/{name}/module.json", name)


# --- Pruefen ---------------------------------------------------------------

def _ordered(specs: dict[str, ModuleSpec]) -> list[ModuleSpec]:
    """
    Abhaengigkeiten zuerst - und ein Zyklus ist ein Startfehler.

    Ein Modul, das ein anderes nutzt, muss nach ihm geladen werden, damit dessen
    `ready()` gelaufen ist. Gibt es keinen solchen Ablauf, gibt es einen Zyklus,
    und den verbietet das White Paper.
    """
    done: list[ModuleSpec] = []
    state: dict[str, str] = {}

    def visit(name: str, path: list[str]) -> None:
        if state.get(name) == "fertig":
            return
        if state.get(name) == "offen":
            kreis = " -> ".join(path[path.index(name):] + [name])
            raise ActivationError(f"Module haengen im Kreis voneinander ab: {kreis}")
        state[name] = "offen"
        for dep in specs[name].depends_on:
            if not is_core_extension(dep):  # Erweiterungen des Core laden ohnehin vor den Modulen
                visit(dep, path + [name])
        state[name] = "fertig"
        done.append(specs[name])

    for name in specs:
        visit(name, [])
    return done


def resolve_product(name: str, root: Path = REPO_ROOT) -> str:
    """
    Der Ordner des Produkts unter `products/`. Der Core nennt keinen Produktnamen:

    - ohne Angabe das einzige Produkt im Ordner (gibt es mehrere, muss `MODULSTACK_PRODUCT` waehlen);
    - ein frueherer Name gilt weiter, wenn das Produkt ihn unter `aliases` fuehrt - so laeuft ein
      Server mit `MODULSTACK_PRODUCT="modulstack_app"` nach der Umbenennung in `websuite` weiter.
    """
    folder = root / "products"
    found = sorted(p.parent.name for p in folder.glob("*/product.json"))
    if not name:
        if len(found) == 1:
            return found[0]
        raise ActivationError(f"MODULSTACK_PRODUCT fehlt - unter products/ liegen {', '.join(found) or 'keine'}.")
    if name in found:
        return name
    for candidate in found:
        try:
            aliases = json.loads((folder / candidate / "product.json").read_text(encoding="utf-8")).get("aliases") or []
        except (OSError, ValueError):
            continue
        if name in aliases:
            return candidate
    return name  # gibt es nicht - `load_product` meldet es mit Pfad


def shipped_modules(root: Path = REPO_ROOT, name: str | None = None) -> frozenset[str]:
    """
    Die Module, die das Produkt ausliefert (`modules` in `product.json`) - ohne Django und ohne die
    Module zu lesen, fuer `installer/kept.py`. Ohne lesbares Produkt: leer.
    """
    try:
        product = resolve_product(name or os.environ.get("MODULSTACK_PRODUCT") or "", root)
        data = _read_json(root / "products" / product / "product.json", f"Das Produkt {product!r}", root)
        return frozenset(_names(data, "modules", f"products/{product}/product.json"))
    except ActivationError:
        return frozenset()


def load_product(
    name: str | None = None, root: Path = REPO_ROOT, data_dir: Path | None = None
) -> Product:
    """
    Das Produkt lesen und pruefen. Wirft `ActivationError` mit dem Grund.

    Mit `data_dir` gilt `modules.json` dort, wenn es sie gibt - sonst das Produkt.
    """
    name = resolve_product(name or os.environ.get("MODULSTACK_PRODUCT") or "", root)
    data = _read_json(root / "products" / name / "product.json", f"Das Produkt {name!r}", root)
    where = f"products/{name}/product.json"
    wanted = _names(data, "modules", where)
    extensions = _names(data, "extensions", where)
    required = _names(data, "required", where)
    disabled: frozenset[str] = frozenset()

    if data_dir is not None:
        try:
            state = read_state(data_dir)
        except StateError as exc:
            raise ActivationError(str(exc)) from exc
        if state is not None:
            wanted, disabled = effective_modules(wanted, state), state.disabled
            where = str(state_path(data_dir))

    if len(set(wanted)) != len(wanted):
        raise ActivationError(f"{where}: ein Modul steht doppelt in der Liste.")

    kern = core_version(root)
    specs: dict[str, ModuleSpec] = {}
    for module in wanted:
        spec = read_module(module, root)
        if not satisfies(kern, spec.requires_core):
            raise ActivationError(
                f"Das Modul {module!r} verlangt den Core {spec.requires_core}, "
                f"dieser ist {kern}."
            )
        specs[module] = spec

    core_ids = core_extension_ids(root)
    for spec in specs.values():
        missing = [d for d in spec.depends_on if d not in specs and d not in core_ids]
        if missing:
            raise ActivationError(
                f"Das Modul {spec.name!r} braucht {', '.join(map(repr, missing))}, "
                f"das in {where} nicht aktiv ist."
            )

    ordered = tuple(_ordered(specs))
    # Zuerst die des Core - Module bauen nie auf ihnen auf, aber ihre Apps gehoeren vor die Module.
    present = tuple(read_extensions(None, kern, root)) + tuple(e for m in ordered for e in read_extensions(m, kern, root))
    # Was das Produkt ausliefern will, muss auch da sein - sonst fehlte still
    # etwas, das die Doku des Produkts verspricht.
    missing_ext = [e for e in extensions if e not in {x.id for x in present}]
    if missing_ext:
        raise ActivationError(
            f"products/{name}/product.json nennt Erweiterungen, die nicht im Ordner ihres "
            f"Moduls liegen: {', '.join(missing_ext)}"
        )

    # Eine Erweiterung, deren weitere Module fehlen, liegt da, wird aber nicht geladen - sie kam
    # mit ihrem Modul, und nicht jeder hat alles (`installed_extensions` nennt, was fehlt).
    found = tuple(e for e in present if all(d in specs or d in core_ids for d in e.depends_on))

    # Die Erweiterungen des Produkts gehoeren fest dazu: fehlt ihnen ein Modul, startet es nicht.
    own = read_product_extensions(name, str(data.get("version", "")), kern, root)
    if own and name in specs:
        raise ActivationError(f"Das Produkt {name!r} heisst wie ein Modul - seine Erweiterungen waeren nicht zu unterscheiden.")
    for ext in own:
        lacking = [d for d in ext.depends_on if d not in specs and d not in core_ids]
        if lacking:
            raise ActivationError(
                f"Die Erweiterung {ext.id!r} des Produkts braucht {', '.join(map(repr, lacking))}, "
                f"das in {where} nicht aktiv ist."
            )
    found += tuple(own)

    not_shipped = [m for m in required if m not in specs]
    if not_shipped:
        raise ActivationError(
            f"products/{name}/product.json: Pflichtmodule fehlen in der Liste: {', '.join(not_shipped)}"
        )

    return Product(
        name=name, modules=ordered, extensions=found,
        label=str(data.get("label", "")), disabled=disabled, required=frozenset(required),
        shipped=frozenset(_names(data, "modules", f"products/{name}/product.json")),
        version=_product_version(data, where), stage=_product_stage(data, where),
        homepage=_homepage(data, where), oidc=_oidc(data, where), legal=_legal(data, where, root),
        license_url=_https(data, "license_url", where),
    )


def _https(data: dict, key: str, where: str) -> str:
    value = data.get(key, "")
    if value and not (isinstance(value, str) and value.startswith("https://") and len(value) <= 300):
        raise ActivationError(f"{where}: '{key}' muss mit https:// beginnen.")
    return (value or "").rstrip("/")


def _homepage(data: dict, where: str) -> str:
    value = data.get("homepage", "")
    if value and not (isinstance(value, str) and value.startswith("https://")):
        raise ActivationError(f"{where}: 'homepage' muss mit https:// beginnen.")
    return value or ""


#: Was `oidc` in `product.json` enthalten darf - alles Text, kurz.
OIDC_KEYS = {"name": 40, "scopes": 200, "admin_group": 100}


def _oidc(data: dict, where: str) -> dict:
    value = data.get("oidc", {})
    if not isinstance(value, dict):
        raise ActivationError(f"{where}: 'oidc' muss ein Objekt sein.")
    unknown = set(value) - set(OIDC_KEYS)
    if unknown:
        raise ActivationError(f"{where}: 'oidc' kennt {', '.join(sorted(unknown))} nicht - nur {', '.join(OIDC_KEYS)}.")
    for key, limit in OIDC_KEYS.items():
        if key in value and not (isinstance(value[key], str) and 0 < len(value[key]) <= limit):
            raise ActivationError(f"{where}: 'oidc.{key}' muss Text mit hoechstens {limit} Zeichen sein.")
    return dict(value)


LEGAL_TEXTS = ("terms", "trademarks", "commercial")


def _legal(data: dict, where: str, root: Path) -> dict:
    value = data.get("legal", {})
    if not isinstance(value, dict):
        raise ActivationError(f"{where}: 'legal' muss ein Objekt sein.")
    unknown = set(value) - {"source_url", *LEGAL_TEXTS}
    if unknown:
        raise ActivationError(f"{where}: 'legal' kennt {', '.join(sorted(unknown))} nicht.")
    url = value.get("source_url", "")
    if url and not (isinstance(url, str) and url.startswith("https://")):
        raise ActivationError(f"{where}: 'legal.source_url' muss mit https:// beginnen.")
    for key in LEGAL_TEXTS:
        if key not in value:
            continue
        rel = value[key]
        # Nur Dateien im Repository - die API liefert sie aus, ein Pfad hinaus waere ein Leck.
        if not isinstance(rel, str) or rel.startswith("/") or ".." in Path(rel).parts or not (root / rel).is_file():
            raise ActivationError(f"{where}: 'legal.{key}' muss eine Datei im Repository sein, nicht {rel!r}.")
    return dict(value)


def _product_version(data: dict, where: str) -> str:
    version = data.get("version", "")
    if version and not VERSION.fullmatch(str(version)):
        raise ActivationError(f"{where}: 'version' muss wie 0.8.0 aussehen, nicht {version!r}.")
    return str(version or "")


def _product_stage(data: dict, where: str) -> str:
    stage = data.get("stage", "release")
    if stage not in STAGES:
        raise ActivationError(f"{where}: 'stage' ist {stage!r} - erlaubt sind {', '.join(STAGES)}.")
    return stage


def parse_extension(data: dict, where: str, module: str, name: str | None = None) -> ExtensionSpec:
    """Eine `extension.json` pruefen - aus dem Ordner oder aus einem Paket."""
    if name is None:
        name = data.get("name")
    check_name(name)
    if data.get("name") != name:
        raise ActivationError(f"{where}: 'name' muss {name!r} lauten, wie der Ordner.")
    if data.get("module") != module:
        raise ActivationError(f"{where}: 'module' muss {module!r} lauten - das Modul, das sie erweitert.")
    for key in ("version", "requires_core"):
        if not isinstance(data.get(key), str):
            raise ActivationError(f"{where}: {key!r} fehlt.")
    parse_version(data["version"])
    satisfies("0.0.0", data["requires_core"])
    requires_module = data.get("requires_module", "")
    if not isinstance(requires_module, str):
        raise ActivationError(f"{where}: 'requires_module' muss eine Bedingung wie '>=0.1' sein.")
    if requires_module:
        satisfies("0.0.0", requires_module)
    stage = data.get("stage", "release")
    if stage not in STAGES:
        raise ActivationError(f"{where}: 'stage' muss {' oder '.join(map(repr, STAGES))} sein.")
    demo_only = data.get("demo_only", False)
    if not isinstance(demo_only, bool):
        raise ActivationError(f"{where}: 'demo_only' muss true oder false sein.")
    preview = data.get("preview", False)
    if not isinstance(preview, bool):
        raise ActivationError(f"{where}: 'preview' muss true oder false sein.")
    depends_on = _names(data, "depends_on", where)
    if module in depends_on:
        raise ActivationError(f"{where}: 'depends_on' nennt das eigene Modul {module!r} - das braucht sie ohnehin.")
    return ExtensionSpec(
        module=module, name=name, version=data["version"], requires_core=data["requires_core"],
        requires_module=requires_module, depends_on=depends_on, label=str(data.get("label", "")),
        permissions=_names(data, "permissions", where),
        npm_dependencies=_names(data, "npm_dependencies", where),
        python_dependencies=_names(data, "python_dependencies", where),
        tested_core=_tested(data, "tested_core", where), tested_module=_tested(data, "tested_module", where),
        demo_only=demo_only, preview=preview,
    )


def read_extensions(module: ModuleSpec | None, kern: str, root: Path = REPO_ROOT) -> list[ExtensionSpec]:
    """
    Die Erweiterungen im Ordner eines Moduls - installiert ist, was dort liegt. Ohne Modul
    (`None`): die des Core, unter `core/extensions/`.

    Passt eine nicht zum Core oder zu ihrem Modul, startet die App nicht und
    nennt sie: eine still fehlende Erweiterung saehe aus wie ein Fehler in ihr.
    """
    owner, owner_version = (module.name, module.version) if module else (CORE, kern)
    return _read_folder(extensions_dir(owner, root), owner, owner_version, kern, root,
                        "module" if module else "core")


def read_product_extensions(product: str, version: str, kern: str, root: Path = REPO_ROOT) -> list[ExtensionSpec]:
    """Die Erweiterungen eines Produkts (`products/<produkt>/extensions/`) - Pflicht, nicht schaltbar."""
    return _read_folder(root / "products" / product / "extensions", product, version, kern, root, "product")


def _read_folder(folder: Path, owner: str, owner_version: str, kern: str, root: Path, scope: str) -> list[ExtensionSpec]:
    out: list[ExtensionSpec] = []
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*/extension.json")):
        name = path.parent.name
        where = _rel(path, root)
        data = _read_json(path, f"Die Beschreibung der Erweiterung {owner}.{name}", root)
        spec = parse_extension(data, where, owner, name)
        if not satisfies(kern, spec.requires_core):
            raise ActivationError(
                f"Die Erweiterung {spec.id!r} verlangt den Core {spec.requires_core}, dieser ist {kern}."
            )
        if spec.requires_module and owner_version and not satisfies(owner_version, spec.requires_module):
            raise ActivationError(
                f"Die Erweiterung {spec.id!r} verlangt {owner} {spec.requires_module}, "
                f"installiert ist {owner_version}."
            )
        has_backend = (path.parent / "backend" / "apps.py").is_file()
        out.append(ExtensionSpec(**{**spec.__dict__, "has_backend": has_backend, "scope": scope}))
    return out


def installed_extensions(module: str, root: Path = REPO_ROOT) -> list[dict]:
    """
    Welche Erweiterungen im Ordner eines Moduls liegen - gelesen, nicht geladen.

    Fuer die Info-Seite: sie soll zeigen, was da ist, auch solange es noch keinen
    Lader gibt. Eine unlesbare `extension.json` wird als solche gemeldet, statt
    die ganze Seite scheitern zu lassen.
    """
    folder = extensions_dir(module, root)
    found = []
    if not folder.is_dir():
        return found
    for path in sorted(folder.glob("*/extension.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            found.append({"name": str(data.get("name") or path.parent.name),
                          "id": f"{module}.{path.parent.name}",
                          "version": str(data.get("version") or "?"),
                          "label": str(data.get("label") or ""),
                          "summary": str(data.get("summary") or ""),
                          # Englisch daneben (`label_en`, `summary_en`) - die Oberflaeche waehlt
                          # nach Sprache und nimmt Deutsch, wo es fehlt (Core 1.3.2).
                          "label_en": str(data.get("label_en") or ""),
                          "summary_en": str(data.get("summary_en") or ""),
                          "depends_on": [str(d) for d in data.get("depends_on") or []],
                          "stage": data.get("stage") if data.get("stage") in STAGES else "release",
                          "tested_core": str(data.get("tested_core") or ""),
                          "tested_module": str(data.get("tested_module") or ""),
                          # Nur auf einer Demo-Instanz - `state.listed_extensions` blendet sie sonst aus.
                          "demo_only": data.get("demo_only") is True,
                          # Vorab-Funktion - nur mit Business-Edition, von Haus aus aus (`state.preview_off`).
                          "preview": data.get("preview") is True})
        except (OSError, ValueError):
            found.append({"name": path.parent.name, "version": "?", "label": "", "error": True})
    return found
