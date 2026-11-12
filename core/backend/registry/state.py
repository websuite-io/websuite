"""
Welche Module installiert sind und welche davon abgeschaltet - zur Laufzeit.

`products/<name>/product.json` ist die Zusammenstellung, mit der ein Produkt
ausgeliefert wird. Was danach installiert, deinstalliert oder abgeschaltet wird,
steht hier: in `DATA_DIR/modules.json`, neben der Datenbank, weil es zum Betrieb
gehoert und nicht zum Code.

    {"modules": ["scripts", "crm"], "disabled": ["crm"], "removed": ["tickets"], "enabled": ["crm.neu"]}

Eine Datei und keine Tabelle, weil `settings.py` sie lesen muss, bevor Django
steht - `modules` entscheidet, was in `INSTALLED_APPS` kommt. Fehlt die Datei,
gilt das Produkt; geschrieben wird sie erst bei der ersten Aenderung.

`removed` sind Module des Produkts, die deinstalliert wurden. Nur sie fehlen
danach - ein Modul, das spaeter ins Produkt kommt, wird geladen, auch wenn die
Datei es noch nicht kennt.

**Abgeschaltet** heisst: das Modul bleibt geladen, Tabellen und Migrationen
bleiben, aber keine Anfrage erreicht es mehr (`module_gate.py`, MCP,
Einstellungen) und die Oberflaeche zeigt es nicht. Dafuer braucht es keinen
Neustart - gelesen wird bei jeder Anfrage, zwischengespeichert nach Aenderungszeit.

Wie `activation.py` ohne Django - bis auf `is_enabled()`, das die laufenden
Einstellungen fragt.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from core.backend.i18n import tr

STATE_FILE = "modules.json"


class StateError(RuntimeError):
    """Die Aenderung geht so nicht. Die Meldung sagt, warum - fuer die Oberflaeche."""


@dataclass(frozen=True)
class ModuleState:
    #: Installiert, in der Reihenfolge der Datei. Die Ladereihenfolge rechnet
    #: `activation.py` aus den Abhaengigkeiten.
    modules: tuple[str, ...] = ()
    disabled: frozenset[str] = field(default_factory=frozenset)
    #: Deinstalliert - auch wenn das Produkt sie nennt.
    removed: frozenset[str] = field(default_factory=frozenset)
    #: Vorab-Funktionen (`"preview": true`), die ein Administrator eingeschaltet hat - sie sind sonst aus.
    enabled: frozenset[str] = field(default_factory=frozenset)


def state_path(data_dir: Path) -> Path:
    return Path(data_dir) / STATE_FILE


def read_state(data_dir: Path) -> ModuleState | None:
    """Die Datei lesen - oder `None`, wenn es sie (noch) nicht gibt."""
    path = state_path(data_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StateError(tr("{path} ist kein gueltiges JSON: {exc}", path=path, exc=exc)) from exc
    modules = data.get("modules", [])
    disabled = data.get("disabled", [])
    removed = data.get("removed", [])
    enabled = data.get("enabled", [])
    if not isinstance(modules, list) or not all(isinstance(m, str) for m in modules):
        raise StateError(tr("{path}: 'modules' muss eine Liste von Namen sein.", path=path))
    if not isinstance(disabled, list) or not all(isinstance(m, str) for m in disabled):
        raise StateError(tr("{path}: 'disabled' muss eine Liste von Namen sein.", path=path))
    if not isinstance(removed, list) or not all(isinstance(m, str) for m in removed):
        raise StateError(tr("{path}: 'removed' muss eine Liste von Namen sein.", path=path))
    if not isinstance(enabled, list) or not all(isinstance(m, str) for m in enabled):
        raise StateError(tr("{path}: 'enabled' muss eine Liste von Namen sein.", path=path))
    return ModuleState(
        tuple(modules),
        # Module beim Namen, Erweiterungen als `<modul>.<name>` - deren Modul muss da sein. Die des
        # Core (`core.<name>`) gehoeren keinem Modul; der Core ist immer da.
        frozenset(m for m in disabled if m.split(".", 1)[0] in modules or m.startswith("core.")),
        frozenset(m for m in removed if m not in modules),
        frozenset(m for m in enabled if "." in m),
    )


def write_state(data_dir: Path, state: ModuleState) -> None:
    """
    Atomar schreiben: erst daneben, dann umbenennen.

    Die vorige Fassung bleibt als `modules.json.prev` liegen - der Installer
    braucht sie, um nach einem gescheiterten Neustart zurueckzukehren.
    """
    path = state_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        os.replace(path, path.with_suffix(".json.prev"))
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(
            {
                "modules": list(state.modules),
                "disabled": sorted(state.disabled),
                "removed": sorted(state.removed),
                **({"enabled": sorted(state.enabled)} if state.enabled else {}),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


# --- Ein- und ausschalten --------------------------------------------------


def with_enabled(
    state: ModuleState, name: str, enabled: bool, depends_on: dict[str, tuple[str, ...]]
) -> ModuleState:
    """
    Den neuen Zustand ausrechnen - oder `StateError`, wenn eine Abhaengigkeit
    dagegen steht. `depends_on` ist Name -> Abhaengigkeiten aller installierten
    Module.

    Ausschalten geht nicht, solange ein eingeschaltetes Modul davon abhaengt;
    einschalten nicht, solange eine Abhaengigkeit aus ist. Beides wird mit Namen
    gemeldet, statt still mitzuschalten: wer das CRM nicht verlieren will,
    soll nicht durch das Ausschalten von Skript davon ueberrascht werden.
    """
    if "." in name:
        return _with_extension_enabled(state, name, enabled, depends_on)
    if name not in state.modules:
        raise StateError(tr("Das Modul {name} ist nicht installiert.", name=repr(name)))
    disabled = set(state.disabled)
    if enabled:
        off = [d for d in depends_on.get(name, ()) if d in disabled]
        if off:
            raise StateError(
                tr("{name} braucht {value} - erst das einschalten.", name=repr(name), value=', '.join(map(repr, off)))
            )
        disabled.discard(name)
    else:
        users = [
            other
            for other in state.modules
            if other != name and other not in disabled and name in depends_on.get(other, ())
        ]
        if users:
            raise StateError(
                tr("{value} braucht {name} - erst das ausschalten.", value=', '.join(map(repr, users)), name=repr(name))
            )
        disabled.add(name)
    return ModuleState(state.modules, frozenset(disabled), state.removed, state.enabled)


def _with_extension_enabled(
    state: ModuleState, ext_id: str, enabled: bool, depends_on: dict[str, tuple[str, ...]]
) -> ModuleState:
    """
    Eine Erweiterung schalten. Ob sie installiert ist, prueft der Aufrufer
    (sie liegt im Ordner); hier nur: ihr Modul muss installiert sein, und
    einschalten geht nicht, solange ihr Modul aus ist.

    Eine Erweiterung des Core (`core.webhooks`) geht nicht aus, solange ein eingeschaltetes
    Modul oder eine eingeschaltete Erweiterung sie in `depends_on` nennt - wie bei Modulen.
    """
    module = ext_id.split(".", 1)[0]
    if module != "core" and module not in state.modules:
        raise StateError(tr("Das Modul {module} ist nicht installiert.", module=repr(module)))
    disabled, chosen = set(state.disabled), set(state.enabled)
    if enabled:
        if module in disabled:
            raise StateError(tr("{ext_id} erweitert {module} - erst das Modul einschalten.", ext_id=repr(ext_id), module=repr(module)))
        disabled.discard(ext_id)
        # Fuer Vorab-Funktionen (`preview`) zaehlt nur, was eingeschaltet wurde - bei anderen schadet es nicht.
        chosen.add(ext_id)
    else:
        users = [
            other
            for other, needs in depends_on.items()
            if other != ext_id and ext_id in needs
            and other not in disabled and other.split(".", 1)[0] not in disabled
        ]
        if module == "core" and users:
            raise StateError(
                tr("{value} braucht {ext_id} - erst das ausschalten.", value=', '.join(map(repr, users)), ext_id=repr(ext_id))
            )
        disabled.add(ext_id)
        chosen.discard(ext_id)
    return ModuleState(state.modules, frozenset(disabled), state.removed, frozenset(chosen))


# --- Zur Laufzeit ----------------------------------------------------------

_cache: dict[Path, tuple[tuple[int, int], ModuleState | None]] = {}


def _cached_state(data_dir: Path) -> ModuleState | None:
    """
    Die Datei, nach Aenderungszeit zwischengespeichert.

    Bei jeder Anfrage gefragt - ein `stat` statt eines Lesens und Parsens.
    Geschrieben wird mit `os.replace`, also hat jede Fassung eine neue
    Inode-Nummer; die zaehlt mit, falls zwei Schreibvorgaenge in denselben
    Zeittakt fallen. Eine unlesbare Datei gilt wie keine, statt jede Anfrage
    scheitern zu lassen; beim naechsten Start meldet `activation.py` sie laut.
    """
    path = state_path(data_dir)
    try:
        stat = path.stat()
    except OSError:
        return None
    stamp = (stat.st_mtime_ns, stat.st_ino)
    cached = _cache.get(path)
    if cached and cached[0] == stamp:
        return cached[1]
    try:
        state = read_state(data_dir)
    except StateError:
        state = None
    _cache[path] = (stamp, state)
    return state


def disabled_modules(data_dir: Path) -> frozenset[str]:
    """Die abgeschalteten Module (zwischengespeichert, `_cached_state`)."""
    state = _cached_state(data_dir)
    return state.disabled if state else frozenset()


#: Wie lange die Antwort „Business oder nicht“ gilt - `is_enabled` fragt bei jeder Anfrage.
BUSINESS_SECONDS = 60
_business: dict = {}


def business_edition(data_dir: Path) -> bool:
    """Laeuft dieser Server als Business (gueltiger Schluessel, `platform/edition.py`)? Eine Minute gemerkt."""
    import time

    from core.backend.platform.edition import edition_path, edition_status

    try:
        stamp = edition_path(data_dir).stat().st_mtime_ns
    except OSError:
        stamp = 0
    key = (str(data_dir), stamp)
    cached = _business.get(key)
    if cached and time.monotonic() - cached[0] < BUSINESS_SECONDS:
        return cached[1]
    answer = edition_status(Path(data_dir))["edition"] == "business"
    _business.clear()
    _business[key] = (time.monotonic(), answer)
    return answer


def preview_off(data_dir: Path) -> frozenset[str]:
    """
    Vorab-Funktionen (`"preview": true` in extension.json), die gerade aus sind: alle ohne Business-Edition,
    sonst die, die kein Administrator eingeschaltet hat (`enabled` in modules.json). Eine Vorab-Funktion bekommt
    Community erst, wenn die Markierung weg ist (entschieden 7.11.2026, `docs/roadmap/v1-3/editionen.md`).
    """
    from django.conf import settings

    previews = {e.id for e in getattr(settings.PRODUCT, "extensions", ()) if getattr(e, "preview", False)}
    if not previews:
        return frozenset()
    if not business_edition(data_dir):
        return frozenset(previews)
    state = _cached_state(data_dir)
    return frozenset(previews - (state.enabled if state else frozenset()))


def effective_off(data_dir: Path) -> frozenset[str]:
    """Was aus ist: abgeschaltet oder eine Vorab-Funktion, die nicht eingeschaltet ist."""
    return disabled_modules(data_dir) | preview_off(data_dir)


def is_installed(module: str) -> bool:
    """
    Ist das Modul (bei einer Erweiterung `<modul>.<name>`: ihr Modul) installiert - gleich, ob an
    oder aus? Nein nur, wenn es deinstalliert wurde (`removed`). Fuer Aufraeum-Empfaenger
    (`connect_receiver(..., cleanup=True)`), die auch bei „aus“ laufen muessen.
    """
    owner = module.split(".", 1)[0]
    if owner == "core":
        return True
    from django.conf import settings

    state = _cached_state(settings.DATA_DIR)
    return state is None or owner not in state.removed


def is_enabled(module: str) -> bool:
    """
    Ist dieses Modul eingeschaltet? Der Core ist es immer. Eine Erweiterung
    (`dashboard.zitat`) nur, wenn sie selbst, ihr Modul und die weiteren Module aus ihrem
    `depends_on` es sind. Nennt ein Modul oder eine Erweiterung eine Erweiterung des Core
    (`core.webhooks`), ruht es, solange die aus ist.
    """
    if module == "core":
        return True
    from django.conf import settings

    off = effective_off(settings.DATA_DIR)
    if module in off or module.split(".", 1)[0] in off:
        return False
    product = settings.PRODUCT
    if "." in module:
        spec = next((e for e in getattr(product, "extensions", ()) if e.id == module), None)
        # Nur fuer die Demo (`"demo_only": true`): ohne `MODULSTACK_DEMO=1` aus, ganz gleich, was
        # `modules.json` sagt - Router, Zeitplaene, Anbieter, MCP fragen alle hier.
        if spec is not None and getattr(spec, "demo_only", False) and not getattr(settings, "DEMO", False):
            return False
        needs = spec.depends_on if spec is not None else ()
    else:
        # Ein Modul, dessen Modul-Abhaengigkeit aus ist, gibt es nicht (`with_enabled`); bleibt
        # die Erweiterung des Core, die eigens ausgeschaltet werden kann.
        spec = product.spec(module) if hasattr(product, "spec") else None
        needs = tuple(d for d in spec.depends_on if d.startswith("core.")) if spec is not None else ()
    return not any(d in off for d in needs)


def listed_extensions(module: str) -> list[dict]:
    """
    Die Erweiterungen im Ordner eines Moduls, wie Einstellungen, Store und Info sie zeigen
    (`activation.installed_extensions`) - ohne die nur fuer die Demo (`demo_only`), solange der
    Server keine Demo ist. Was hier fehlt, laesst sich nicht schalten und gilt vorn als aus.
    """
    from django.conf import settings

    from core.backend.registry.activation import installed_extensions

    demo = bool(getattr(settings, "DEMO", False))
    # Vorab-Funktionen (`preview`) sieht nur ein Server mit Business-Edition.
    business = business_edition(settings.DATA_DIR)
    return [e for e in installed_extensions(module)
            if (demo or not e.get("demo_only")) and (business or not e.get("preview"))]


def effective_modules(product_modules, state: ModuleState | None) -> tuple[str, ...]:
    """
    Welche Module laufen: was die Datei nennt, dazu jedes Modul des Produkts,
    das weder dort steht noch deinstalliert wurde. Ohne Datei: das Produkt.
    """
    if state is None:
        return tuple(product_modules)
    extra = [m for m in product_modules if m not in state.modules and m not in state.removed]
    return (*state.modules, *extra)
