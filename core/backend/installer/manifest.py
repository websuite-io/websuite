"""
Was ein Modulpaket sein muss, bevor irgendetwas davon auf die Platte kommt.

Diese Datei ist die Tuerschwelle. Alles, was sie durchlaesst, wird danach
entpackt, gebaut, migriert und ausgefuehrt - mit den Rechten des
Serverprozesses. Deshalb gilt hier durchgehend: **im Zweifel ablehnen**, und
jede Ablehnung mit einem Satz, der sagt, was zu tun ist.

**Ein Paket ist ein Modulordner als ZIP** - `module.json` an der Wurzel,
daneben `backend/`, `frontend/`, `routes/` und was das Modul sonst mitbringt.
Beschrieben wird es mit derselben `module.json` wie ein eingebautes Modul und
geprueft mit derselben Regel (`activation.parse_module`): was sich installieren
laesst, muss danach auch starten. Gebaut wird es mit dem Core zusammen
(`npm run build`), deshalb gibt es keine Svelte-Fassung und keine
Schnittstellenversion zu vergleichen - `requires_core` sagt alles.

Bewusst ohne Django-Abhaengigkeit: was hier steht, ist rechenbar und damit
pruefbar, ohne Datenbank und ohne Request.
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from core.backend.registry.activation import (
    ActivationError,
    ExtensionSpec,
    ModuleSpec,
    check_name,
    core_extension_ids,
    parse_extension,
    parse_module,
    satisfies,
)
from core.backend.i18n import tr

MANIFEST_NAME = "module.json"
#: Ein Paket mit `extension.json` statt `module.json` ist eine Erweiterung - es
#: kommt in `modules/<modul>/extensions/<name>/`.
EXTENSION_MANIFEST = "extension.json"

#: Namen, die der Core selbst belegt. Ein Modul heisst zugleich wie sein Ordner,
#: sein Django-`app_label`, sein Tabellenpraefix und seine Adresse (`/<name>`).
#:
#: Die Django-App-Labels sind der schaerfere Fall: zwei Apps mit demselben Label
#: sind kein verdeckter Pfad, sondern ein Server, der nicht mehr hochkommt
#: (`Application labels aren't unique`) - und das faellt erst beim Neustart nach
#: der Installation auf. Installierte Module sind nicht hier, sondern in
#: `taken` von `check_installable()`: ihr Name ist belegt, solange sie da sind.
RESERVED_IDS = frozenset(
    {
        # Pfade und Praefixe der Plattform
        "core", "api", "account", "db", "media", "static", "modules", "module",
        "plugins", "plugin", "settings", "login", "logout", "passwort", "assets", "app",
        "_app", "m", "runtime", "dashboard", "desktop", "einrichtung", "health", "info", "keys", "mcp", "oauth",
        # Django-App-Labels: hier haengt der Start des Servers dran
        "admin", "auth", "contenttypes", "sessions", "messages", "staticfiles",
    }
)

#: Was ein Modul anfordern darf. Unbekanntes wird abgelehnt, nicht ignoriert -
#: eine Berechtigung, die niemand prueft, ist schlimmer als keine.
#: `public` heisst: das Modul meldet Endpunkte ohne Anmeldung an
#: (`register_router(..., public=True)`), `portal`: Endpunkte fuer Portal-Konten
#: (`register_router(..., portal=True)`).
KNOWN_PERMISSIONS = frozenset({"db", "media", "network", "portal", "public", "settings"})

# --- Grenzen -----------------------------------------------------------------
#
# Alle drei gegen dieselbe Angriffsform: ein kleines Archiv, das beim Entpacken
# die Platte fuellt. Die Zahlen sind grosszuegig fuer ein ehrliches Modul und
# eng fuer eine Bombe.

MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_UNPACKED_BYTES = 256 * 1024 * 1024
MAX_ENTRIES = 5_000
#: Verhaeltnis entpackt zu gepackt. Text komprimiert gut, aber nicht 200-fach.
MAX_COMPRESSION_RATIO = 200

MAX_MANIFEST_BYTES = 64 * 1024

#: Was nicht in ein Paket gehoert - es waere Ballast oder ein Versuch, am Bauen
#: vorbei etwas mitzubringen.
FORBIDDEN_PARTS = frozenset({"node_modules", ".git", ".svelte-kit"})


class ManifestError(ValueError):
    """Ein Satz, der in die Oberflaeche darf."""


def parse_manifest(raw: bytes | str) -> ModuleSpec:
    """`module.json` eines Pakets lesen und auf Form pruefen."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ManifestError(tr("module.json ist unplausibel gross."))
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ManifestError(tr("module.json ist nicht UTF-8."))
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ManifestError(tr("module.json ist kein gültiges JSON: {error}", error=error))
    if not isinstance(data, dict):
        raise ManifestError(tr("module.json muss ein Objekt sein."))

    # Reserviert zuerst, Form danach: „ist vom Core belegt" sagt dem Autor, was
    # los ist, waehrend „ungueltiger Name" ihn den Fehler bei sich suchen laesst.
    if data.get("name") in RESERVED_IDS:
        raise ManifestError(tr("Der Name {value} ist vom Core belegt.", value=repr(data.get('name'))))
    try:
        spec = parse_module(data, "module.json")
    except ActivationError as error:
        raise ManifestError(str(error)) from error

    unknown = set(spec.permissions) - KNOWN_PERMISSIONS
    if unknown:
        raise ManifestError("Unbekannte Berechtigung: " + ", ".join(sorted(unknown)) + ".")
    return spec


def missing_python(names) -> list[str]:
    """Welche dieser Python-Pakete auf dem Server fehlen (Core 1.3.8) - installiert wird nie aus einem Modul heraus."""
    from importlib.metadata import PackageNotFoundError, distribution

    out = []
    for name in names:
        try:
            distribution(name)
        except PackageNotFoundError:
            out.append(name)
    return sorted(out)


def check_installable(
    spec: ModuleSpec,
    *,
    core_version: str,
    taken: set[str] | frozenset[str],
    installed: set[str] | frozenset[str],
    npm_packages: set[str] | frozenset[str],
) -> None:
    """
    Passt dieses Paket zu *diesem* Server?

    `taken` sind alle Namen, die schon belegt sind - installierte Module und
    Ordner unter `modules/`; `installed` die Module, die laufen (fuer
    `depends_on`); `npm_packages` die Abhaengigkeiten aus `package.json`.
    """
    if spec.name in taken:
        raise ManifestError(
            tr("Ein Modul namens {name} ist bereits installiert. Erst deinstallieren, dann die neue Fassung installieren.", name=repr(spec.name))
        )
    if not satisfies(core_version, spec.requires_core):
        raise ManifestError(
            tr("Das Modul verlangt den Core {requires_core}, hier läuft {core_version}.", requires_core=spec.requires_core, core_version=core_version)
        )
    # Eine Erweiterung des Core (`core.webhooks`) ist da, wenn sie im Core liegt.
    missing = [d for d in spec.depends_on if d not in installed and d not in core_extension_ids()]
    if missing:
        raise ManifestError(
            tr("Das Modul braucht {value} - erst das installieren.", value=', '.join(map(repr, missing)))
        )
    npm_missing = [p for p in spec.npm_dependencies if p not in npm_packages]
    if npm_missing:
        raise ManifestError(
            "Das Modul braucht npm-Pakete, die der Core nicht hat: "
            + ", ".join(npm_missing)
            + ". Module bringen keine eigenen Pakete mit."
        )
    python_missing = missing_python(spec.python_dependencies)
    if python_missing:
        raise ManifestError(tr("Das Modul braucht Python-Pakete, die dieser Server nicht hat: {missing}. Module bringen "
                               "keine eigenen Pakete mit.", missing=", ".join(python_missing)))


def normalize_version(value: str) -> str:
    """`^5.46.1`, `~5.46.1`, `v5.46.1`, ` 5.46.1 ` -> `5.46.1`."""
    return value.strip().lstrip("^~=v ").strip()


# --- Das Archiv --------------------------------------------------------------


def is_safe_member(name: str) -> bool:
    """
    Darf dieser Eintrag an den Pfad, den sein Name behauptet?

    Vier Angriffe, alle schon in freier Wildbahn gesehen:
      - `../../etc/passwd`        - Ausbruch nach oben
      - `/etc/passwd`             - absoluter Pfad
      - `C:\\Windows\\...`          - Laufwerksbuchstabe
      - `a/../../b`               - Ausbruch in der Mitte, nicht am Anfang

    Backslashes werden vorher zu Schraegstrichen, weil ein unter Windows
    gepacktes Archiv sie benutzt und `PurePosixPath` sie sonst fuer einen
    gewoehnlichen Namensbestandteil haelt.
    """
    if not name or name in (".", ".."):
        return False
    if "\x00" in name:
        return False

    normalisiert = name.replace("\\", "/")

    if normalisiert.startswith("/"):
        return False
    if re.match(r"^[A-Za-z]:", normalisiert):
        return False

    teile = PurePosixPath(normalisiert).parts
    if any(teil == ".." for teil in teile):
        return False

    return True


def _ist_symlink(info: zipfile.ZipInfo) -> bool:
    """
    Ein Symlink im Archiv zeigt nach dem Entpacken, wohin er will.

    ZIP speichert den Unix-Modus in den oberen 16 Bit von `external_attr`;
    `0o120000` ist `S_IFLNK`. Ohne diese Pruefung koennte ein Paket eine
    harmlose Datei anlegen, die auf `/etc/passwd` zeigt, und ein spaeterer
    Schreibzugriff ginge dorthin.
    """
    return (info.external_attr >> 16) & 0o170000 == 0o120000


@dataclass
class ArchiveReport:
    members: list = field(default_factory=list)
    unpacked_bytes: int = 0


def check_archive(
    archive: zipfile.ZipFile,
    *,
    archive_bytes: int | None = None,
    max_archive_bytes: int | None = MAX_ARCHIVE_BYTES,
    max_unpacked_bytes: int = MAX_UNPACKED_BYTES,
    max_entries: int = MAX_ENTRIES,
    max_ratio: float = MAX_COMPRESSION_RATIO,
    was: str | None = None,
) -> ArchiveReport:
    """
    Das ganze Archiv pruefen, **bevor** ein einziger Eintrag entpackt wird.

    Die Reihenfolge ist der Punkt: wer erst entpackt und dann prueft, hat die
    Datei schon geschrieben. Deshalb laeuft alles hier ueber `infolist()`, das
    nur das Inhaltsverzeichnis liest.

    Die Grenzen sind die eines Plugin-Pakets. Wer ein anderes Archiv prueft -
    eine Sicherung mit Aufnahmen ist schnell Gigabytes gross -, gibt eigene mit;
    `was` steht dann vorn in der Meldung (ohne: „Das Paket“).
    """
    was = was or tr("Das Paket")
    if archive_bytes is not None and max_archive_bytes is not None and archive_bytes > max_archive_bytes:
        raise ManifestError(tr("{was} ist größer als {mb} MB.", was=was, mb=max_archive_bytes // (1024 * 1024)))

    infos = archive.infolist()
    if len(infos) > max_entries:
        raise ManifestError(tr("{was} enthält mehr als {max_entries} Einträge.", was=was, max_entries=max_entries))

    gesamt = 0
    gepackt = 0
    members = []

    for info in infos:
        if not is_safe_member(info.filename):
            raise ManifestError(
                tr("{was} enthält einen Eintrag, der aus dem Zielverzeichnis herauszeigt: {filename}", was=was, filename=repr(info.filename))
            )
        if _ist_symlink(info):
            raise ManifestError(tr("{was} enthält eine symbolische Verknüpfung: {filename}", was=was, filename=repr(info.filename)))

        gesamt += info.file_size
        gepackt += info.compress_size
        if gesamt > max_unpacked_bytes:
            raise ManifestError(
                tr("{was} entpackt sich auf mehr als {mb} MB.", was=was, mb=max_unpacked_bytes // (1024 * 1024))
            )
        members.append(info)

    # Erst am Ende, auf die Summe: ein einzelner stark komprimierbarer Eintrag
    # (eine grosse leere Datei) ist harmlos, das Verhaeltnis ueber das ganze
    # Archiv ist es nicht.
    if gepackt > 0 and gesamt / gepackt > max_ratio:
        raise ManifestError(tr("{was} komprimiert unplausibel stark und wird abgelehnt.", was=was))

    return ArchiveReport(members=members, unpacked_bytes=gesamt)


@dataclass(frozen=True)
class Package:
    """Was ein Paket ist: ein Modul oder eine Erweiterung - mit ihrer Beschreibung."""

    kind: str  # module | extension
    spec: ModuleSpec | ExtensionSpec

    @property
    def id(self) -> str:
        """`crm` oder `dashboard.zitat` - so heisst es im Auftrag und in `modules.json`."""
        return self.spec.name if self.kind == "module" else self.spec.id

    @property
    def app_label(self) -> str:
        return self.spec.name if self.kind == "module" else self.spec.app_label

    @property
    def title(self) -> str:
        return f"{self.spec.label or self.id} {self.spec.version}"


def read_package(archive: zipfile.ZipFile) -> Package:
    """`module.json` oder `extension.json` an der Wurzel - beides waere ein Widerspruch."""
    names = set(archive.namelist())
    if MANIFEST_NAME in names and EXTENSION_MANIFEST in names:
        raise ManifestError(tr("Das Paket hat module.json und extension.json - es kann nur eins sein."))
    if EXTENSION_MANIFEST in names:
        raw = archive.read(EXTENSION_MANIFEST)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ManifestError(tr("extension.json ist unplausibel groß."))
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise ManifestError(tr("extension.json ist kein gültiges JSON: {exc}", exc=exc)) from exc
        if not isinstance(data, dict):
            raise ManifestError(tr("extension.json muss ein Objekt sein."))
        try:
            check_name(data.get("module"))
            spec = parse_extension(data, "extension.json", data["module"])
        except ActivationError as exc:
            raise ManifestError(str(exc)) from exc
        unknown = sorted(set(spec.permissions) - KNOWN_PERMISSIONS)
        if unknown:
            raise ManifestError(tr("Unbekannte Berechtigung: {unknown}.", unknown=', '.join(unknown)))
        return Package("extension", spec)
    return Package("module", read_manifest_from(archive))


def check_extension_installable(
    spec: ExtensionSpec,
    *,
    core_version: str,
    module_versions: dict[str, str],
    taken: set[str] | frozenset[str],
    npm_packages: set[str] | frozenset[str],
    update: bool = False,
) -> None:
    """Passt diese Erweiterung zu *diesem* Server - zu Core und Modul?"""
    if spec.module not in module_versions:
        raise ManifestError(tr("{id} erweitert {module} - das ist nicht installiert.", id=repr(spec.id), module=repr(spec.module)))
    if spec.id in taken and not update:
        raise ManifestError(tr("Die Erweiterung {id} ist bereits installiert - aktualisieren statt installieren.", id=repr(spec.id)))
    if spec.id not in taken and update:
        raise ManifestError(tr("Die Erweiterung {id} ist nicht installiert - nichts zu aktualisieren.", id=repr(spec.id)))
    if not satisfies(core_version, spec.requires_core):
        raise ManifestError(tr("{id} verlangt den Core {requires_core}, dieser ist {core_version}.", id=repr(spec.id), requires_core=spec.requires_core, core_version=core_version))
    if spec.requires_module and not satisfies(module_versions[spec.module], spec.requires_module):
        raise ManifestError(
            tr("{id} verlangt {module} {requires_module}, installiert ist {value}.", id=repr(spec.id), module=spec.module, requires_module=spec.requires_module, value=module_versions[spec.module])
        )
    missing = sorted(set(spec.npm_dependencies) - set(npm_packages))
    if missing:
        raise ManifestError(tr("Dem Core fehlen npm-Pakete: {missing}.", missing=', '.join(missing)))
    python_missing = missing_python(spec.python_dependencies)
    if python_missing:
        raise ManifestError(tr("Das Modul braucht Python-Pakete, die dieser Server nicht hat: {missing}. Module bringen "
                               "keine eigenen Pakete mit.", missing=", ".join(python_missing)))


def check_bundled_extensions(
    archive: zipfile.ZipFile,
    module: str,
    *,
    core_version: str,
    npm_packages: set[str] | frozenset[str],
) -> None:
    """
    Die Erweiterungen, die ein Modulpaket mitbringt (`extensions/<name>/extension.json`) - sie
    kommen mit dem Modul und muessen deshalb ebenso zu *diesem* Server passen: gueltige
    Beschreibung, Core, bekannte Rechte, npm-Pakete des Core.
    """
    for name in sorted(archive.namelist()):
        parts = name.split("/")
        if len(parts) != 3 or parts[0] != "extensions" or parts[2] != EXTENSION_MANIFEST:
            continue
        where = name
        raw = archive.read(name)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ManifestError(tr("{where} ist unplausibel groß.", where=where))
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ManifestError(tr("{where} muss ein Objekt sein.", where=where))
            spec = parse_extension(data, where, module, parts[1])
        except ValueError as exc:
            raise ManifestError(tr("{where}: {exc}", where=where, exc=exc)) from exc
        except ActivationError as exc:
            raise ManifestError(str(exc)) from exc
        if not satisfies(core_version, spec.requires_core):
            raise ManifestError(tr("{id} verlangt den Core {requires_core}, dieser ist {core_version}.", id=repr(spec.id), requires_core=spec.requires_core, core_version=core_version))
        unknown = sorted(set(spec.permissions) - KNOWN_PERMISSIONS)
        if unknown:
            raise ManifestError(tr("{id}: unbekannte Berechtigung {unknown}.", id=repr(spec.id), unknown=', '.join(unknown)))
        missing = sorted(set(spec.npm_dependencies) - set(npm_packages))
        if missing:
            raise ManifestError(tr("{id} braucht npm-Pakete, die der Core nicht hat: {missing}.", id=repr(spec.id), missing=', '.join(missing)))


def read_manifest_from(archive: zipfile.ZipFile) -> ModuleSpec:
    """`module.json` an der Wurzel - nicht irgendwo im Baum."""
    try:
        with archive.open(MANIFEST_NAME) as handle:
            return parse_manifest(handle.read(MAX_MANIFEST_BYTES + 1))
    except KeyError:
        raise ManifestError(
            tr("Im Paket fehlt module.json an der obersten Ebene. Gepackt wird der "
            "Inhalt des Modulordners, nicht der Ordner selbst (npm run pack).")
        )


_LABEL = re.compile(r"""^\s*label\s*=\s*['"]([^'"]+)['"]""", re.MULTILINE)


def check_layout(archive: zipfile.ZipFile, spec: ModuleSpec | Package) -> None:
    """
    Der Aufbau eines Modulordners - ohne ihn zu entpacken.

    - nichts aus `node_modules/`, `.git/`, `.svelte-kit/`
    - ein `backend/` braucht `backend/apps.py`, und deren `label` muss der
      Name des Moduls sein: Django kennt das Modul unter diesem Label, Tabellen
      und Migrationen haengen daran
    """
    names = archive.namelist()
    for name in names:
        parts = PurePosixPath(name.replace("\\", "/")).parts
        if FORBIDDEN_PARTS & set(parts):
            raise ManifestError(tr("Das Paket enthält {name} - das gehört nicht hinein.", name=repr(name)))

    has_backend = any(n.startswith("backend/") for n in names)
    if not has_backend:
        return
    try:
        apps = archive.read("backend/apps.py").decode("utf-8", errors="replace")
    except KeyError:
        raise ManifestError(tr("Das Paket hat ein backend/, aber keine backend/apps.py."))
    # Ein Modul heisst wie sein Label; eine Erweiterung `<modul>_<name>`.
    expected = spec.app_label if isinstance(spec, Package) else spec.name
    match = _LABEL.search(apps)
    if match and match.group(1) != expected:
        raise ManifestError(
            tr("backend/apps.py setzt label = {value}, erwartet ist {expected}.", value=repr(match.group(1)), expected=repr(expected))
        )
