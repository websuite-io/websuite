"""
Community-Quellen des Store (Store 0.2, Core 1.3.9 - ein Repository).

Die Module der WebSuite liegen im Baum und kommen mit ihrem Update; der Store laedt sie nicht.
Was von aussen kommt, kommt aus einer **Quelle**, die ein Administrator hinterlegt hat:

- ``catalog`` - eine ``https://…/katalog.json`` im Format von ``catalog.py``; Signatur
  ``katalog.json.sig`` daneben, je Quelle nur angezeigt oder verlangt;
- ``git`` - ein oeffentliches Repository auf Forgejo/Gitea, GitHub oder GitLab mit **einem** Modul
  (``module.json`` an der Wurzel). Versionen sind Tags (``v1.2.3``), das Paket ist das Archiv des Tags,
  das der Host selbst baut - kein git auf dem Server.

Dazu die Quelle des Betreibers aus der Umgebung (``MODULSTACK_STORE_CATALOG``, Kennung ``env``), wie
bisher. Hochgeladene Pakete haben keine Quelle, nur die Herkunft „hochgeladen“.

**Sicherheit** (``docs/konzept/sicherheit.md``): Adressen von Administratoren gehen nur ins Internet
(``public_only``, keine Ziele im eigenen Netz), nur ueber ``https://``, **ohne Weiterleitungen**, mit
Groessengrenzen vor dem Lesen. Jedes Paket geht danach durch denselben Installer wie ein hochgeladenes
(``enqueue_package``): Archiv pruefen, ``module.json``, ``requires_core``, ``depends_on``, npm-Pakete,
Rechte, Name eines eingebauten Moduls abgelehnt.

**Pruefsumme und Signatur:** Ein Katalog nennt die SHA-256 jedes Pakets; signiert ist er, wenn der
Schluessel der Quelle (oder, ohne eigenen, ``core/keys/allowed_signers``) genau seine Bytes
unterschrieben hat. Bei Git gibt es keinen Katalog: der Store rechnet die **Inhaltspruefsumme** des
Pakets (``content_manifest``) und merkt sie je Tag beim ersten Einspielen - aendert sich ein Tag
danach, lehnt er ab. Verlangt die Quelle eine Signatur, muss der Tag ``.websuite/paket.sig`` tragen:
eine SSH-Signatur ueber die Inhaltsliste (``npm run module:package -- … --sign``).
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import secrets
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urljoin, urlsplit

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from core.backend.i18n import tr
from core.backend.installer.manifest import MAX_ARCHIVE_BYTES, ManifestError, check_archive
from core.backend.outbound import OutboundError
from core.backend.outbound import client as outbound
from core.backend.registry.activation import ActivationError, check_name, parse_version, satisfies, version_key

from . import catalog
from .catalog import CatalogError

FILE = "store-sources.json"
MAX_SOURCES = 20
KINDS = ("catalog", "git")
FORGES = ("forgejo", "github", "gitlab")
#: Zweck der Signatur eines Pakets aus Git - eine Signatur fuer etwas anderes gilt nicht.
PACKAGE_NAMESPACE = "modulstack-paket"
#: Wo im Tag die Signatur liegt - versteckt, also nicht im Paket und nicht in der Inhaltsliste.
SIGNATURE_PATH = ".websuite/paket.sig"
#: Ein oeffentlicher Schluessel in einer Zeile, ohne Optionen - so kann er in `allowed_signers` nichts
#: anderes erlauben als genau sich selbst.
KEY_LINE = re.compile(
    r"^(ssh-ed25519|sk-ssh-ed25519@openssh\.com|ecdsa-sha2-nistp(?:256|384|521)|ssh-rsa) [A-Za-z0-9+/]{40,2000}={0,3}"
    r"(?: [\w.@+-]{1,100})?$"
)
TAG = re.compile(r"^v?(\d+\.\d+\.\d+(?:-(?:alpha|beta)\.\d+)?)$")
#: Wie viele der neuesten Tags der Store ansieht - je Tag eine kleine Datei (`module.json`).
MAX_TAGS = 5
MAX_CATALOG_BYTES = 4 * 1024 * 1024
MAX_SMALL_BYTES = 256 * 1024
CACHE_SECONDS = 600
#: Was nicht ins Paket kommt - wie `npm run pack` (`core/tools/pack-module.mjs`).
SKIP_PARTS = {"__pycache__", "node_modules"}


class SourceError(CatalogError):
    """Ein Satz fuer die Oberflaeche - ohne Pfade oder Innereien."""


@dataclass
class Source:
    id: str
    kind: str
    url: str
    label: str = ""
    forge: str = ""
    require_signature: bool = False
    signer: str = ""
    auto: bool = False
    pins: dict = field(default_factory=dict)
    added: str = ""
    #: Die Quelle des Betreibers (`MODULSTACK_STORE_CATALOG`): fest, darf ins eigene Netz und Dateien nennen.
    operator: bool = False

    def public(self) -> dict:
        return {"id": self.id, "kind": self.kind, "url": self.url, "label": self.label or display(self.url),
                "forge": self.forge, "requireSignature": self.require_signature, "signer": self.signer,
                "auto": self.auto, "added": self.added, "operator": self.operator}

    def origin(self) -> dict:
        """
        Was der Installer sich merkt und der Store jedem Konto am Modul zeigt. Die Adresse des
        Betreibers nicht - sie ist womoeglich ein Pfad auf dem Server oder ein privater Rechner.
        """
        if self.operator:
            return {"kind": "env", "source": self.id, "label": self.label}
        return {"kind": self.kind, "source": self.id, "label": self.label or display(self.url), "url": self.url}


def display(url: str) -> str:
    """`https://github.com/owner/repo` -> `github.com/owner/repo`."""
    parts = urlsplit(url)
    return (parts.hostname or "") + parts.path.rstrip("/")


# --- Gespeichert ---------------------------------------------------------------------------------


def _file() -> Path:
    return Path(settings.DATA_DIR) / FILE


def _read() -> list[dict]:
    try:
        data = json.loads(_file().read_text())
    except (OSError, ValueError):
        return []
    rows = data.get("sources") if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _write(rows: list[dict]) -> None:
    path = _file()
    tmp = path.with_suffix(".neu")
    tmp.write_text(json.dumps({"sources": rows}, indent=1))
    tmp.replace(path)


def _from_row(row: dict) -> Source | None:
    try:
        return Source(id=str(row["id"]), kind=str(row["kind"]), url=str(row["url"]), label=str(row.get("label") or ""),
                      forge=str(row.get("forge") or ""), require_signature=bool(row.get("require_signature")),
                      signer=str(row.get("signer") or ""), auto=bool(row.get("auto")),
                      pins=dict(row.get("pins") or {}), added=str(row.get("added") or ""))
    except (KeyError, TypeError, ValueError):
        return None


def _to_row(source: Source) -> dict:
    return {"id": source.id, "kind": source.kind, "url": source.url, "label": source.label, "forge": source.forge,
            "require_signature": source.require_signature, "signer": source.signer, "auto": source.auto,
            "pins": source.pins, "added": source.added}


def operator_source() -> Source | None:
    """Die Quelle aus der Umgebung - wie bis Store 0.1 (`MODULSTACK_STORE_CATALOG`)."""
    from core.backend.platform.update_state import preferences

    location = catalog.source()
    if not location:
        return None
    try:
        auto = bool(preferences().get("auto"))
    except Exception:  # noqa: BLE001 - ohne lesbare Vorgaben eben nicht automatisch
        auto = False
    return Source(id="env", kind="catalog", url=location, label=tr("Betreiber"), operator=True,
                  require_signature=catalog.require_signature(), auto=auto)


def configured() -> list[Source]:
    return [s for s in (_from_row(r) for r in _read()) if s is not None]


def all_sources() -> list[Source]:
    """Erst die des Betreibers, dann die hinterlegten - in der Reihenfolge des Hinzufuegens."""
    env = operator_source()
    return ([env] if env else []) + configured()


def get(source_id: str) -> Source | None:
    return next((s for s in all_sources() if s.id == source_id), None)


# --- Pruefen, was ein Administrator eintraegt ----------------------------------------------------


def check_url(url, kind: str) -> str:
    if not isinstance(url, str) or not url.strip() or len(url) > 500:
        raise SourceError(tr("Die Adresse fehlt oder ist zu lang."))
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise SourceError(tr("Quellen nur über https://."))
    if parts.username or parts.password or "@" in parts.netloc:
        raise SourceError(tr("Keine Zugangsdaten in der Adresse."))
    if parts.fragment or (kind == "git" and parts.query):
        raise SourceError(tr("Die Adresse darf weder # noch ? enthalten."))
    if kind == "git":
        path = parts.path.strip("/").removesuffix(".git")
        segments = [p for p in path.split("/") if p]
        if len(segments) < 2 or any(not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", p) or p in (".", "..") for p in segments):
            raise SourceError(tr("Ein Git-Repository braucht die Form https://host/besitzer/repository."))
        url = f"https://{parts.netloc}/{'/'.join(segments)}"
    return url


def check_signer(value) -> str:
    value = (value or "").strip() if isinstance(value, str) else ""
    if value and not KEY_LINE.fullmatch(value):
        raise SourceError(tr("Der Schlüssel muss eine Zeile wie „ssh-ed25519 AAAA… name“ sein."))
    return value


def forge_of(url: str, wanted: str = "") -> str:
    host = (urlsplit(url).hostname or "").lower()
    if host == "github.com":
        return "github"
    if host == "gitlab.com":
        return "gitlab"
    return wanted if wanted in FORGES and wanted != "github" else "forgejo"


def add(body: dict) -> Source:
    """Eine Quelle anlegen - sie muss sich laden lassen, sonst wird sie nicht gespeichert."""
    kind = body.get("kind")
    if kind not in KINDS:
        raise SourceError(tr("Art der Quelle: catalog oder git."))
    rows = _read()
    if len(rows) >= MAX_SOURCES:
        raise SourceError(tr("Höchstens {n} Quellen.", n=MAX_SOURCES))
    url = check_url(body.get("url"), kind)
    if any(r.get("url") == url for r in rows):
        raise SourceError(tr("Diese Quelle gibt es schon."))
    source = Source(id="s-" + secrets.token_hex(4), kind=kind, url=url,
                    label=str(body.get("label") or "").strip()[:60],
                    forge=forge_of(url, str(body.get("forge") or "")) if kind == "git" else "",
                    require_signature=bool(body.get("require_signature")),
                    signer=check_signer(body.get("signer")), added=timezone.now().isoformat())
    source.auto = _check_auto(source, bool(body.get("auto")))
    # Vor dem Speichern einmal laden: was sich nicht laden laesst, gehoert nicht in die Liste.
    load(source, refresh=True)
    rows.append(_to_row(source))
    _write(rows)
    return source


def change(source_id: str, body: dict) -> Source:
    """Name, Signatur, Schluessel und Automatik - Art und Adresse nicht (dann eine neue Quelle)."""
    rows = _read()
    row = next((r for r in rows if r.get("id") == source_id), None)
    source = _from_row(row) if row else None
    if source is None:
        raise LookupError(source_id)
    if "label" in body:
        source.label = str(body.get("label") or "").strip()[:60]
    if "require_signature" in body:
        source.require_signature = bool(body.get("require_signature"))
    if "signer" in body:
        source.signer = check_signer(body.get("signer"))
    source.auto = _check_auto(source, bool(body.get("auto", source.auto)))
    if source.require_signature:
        load(source, refresh=True)  # verlangt: die Signatur muss jetzt gelten
    rows[rows.index(row)] = _to_row(source)
    _write(rows)
    _forget_cache(source)
    return source


def remove(source_id: str) -> None:
    rows = _read()
    left = [r for r in rows if r.get("id") != source_id]
    if len(left) == len(rows):
        raise LookupError(source_id)
    _write(left)


def pin(source: Source, tag: str, digest: str) -> None:
    """Die Inhaltspruefsumme eines Tags merken - danach muss jeder Abruf dieses Tags dieselbe ergeben."""
    if source.operator or source.kind != "git":
        return
    rows = _read()
    for row in rows:
        if row.get("id") == source.id:
            row.setdefault("pins", {})[tag] = digest
    _write(rows)
    source.pins[tag] = digest


def _check_auto(source: Source, wanted: bool) -> bool:
    """Von selbst nur aus signierten Quellen - fremder Code nachts ohne Signatur waere ein offenes Tor."""
    if wanted and not source.require_signature:
        raise SourceError(tr("Automatische Updates nur, wenn die Quelle eine Signatur verlangt."))
    return wanted


# --- Abrufen -------------------------------------------------------------------------------------


def _fetch(url: str, *, limit: int, purpose: str, missing_ok: bool = False) -> bytes | None:
    """
    Eine Datei holen: nur https, nur ins Internet (`public_only`), keiner Weiterleitung folgen, nicht
    mehr als `limit` Bytes lesen, kein Token. `missing_ok`: 404 ist `None` (eine fehlende Signatur).
    """
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise SourceError(tr("Quellen nur über https://."))
    try:
        response, body = outbound.stream("GET", url, purpose=purpose, public_only=True, timeout=60)
    except OutboundError as exc:
        raise SourceError(str(exc)) from exc  # nennt den Rechner, nie Inhalt oder Kopf
    try:
        if 300 <= response.status_code < 400:
            raise SourceError(tr("{host} leitet weiter - Weiterleitungen folgt der Store nicht.", host=parts.hostname))
        if response.status_code == 404 and missing_ok:
            return None
        if response.status_code >= 400:
            raise SourceError(tr("{host} antwortet mit {status}.", host=parts.hostname, status=response.status_code))
        declared = response.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > limit:
            raise SourceError(tr("Die Datei von {host} ist zu groß.", host=parts.hostname))
        out = bytearray()
        for chunk in body:
            out += chunk
            if len(out) > limit:
                raise SourceError(tr("Die Datei von {host} ist zu groß.", host=parts.hostname))
        return bytes(out)
    finally:
        body.close()


def _allowed_file(source: Source, folder: str) -> Path | None:
    """`allowed_signers` fuer den Schluessel der Quelle - ohne eigenen: der des Core."""
    if not source.signer:
        return None
    path = Path(folder) / "allowed_signers"
    path.write_text(f'quelle namespaces="{catalog.SIGNATURE_NAMESPACE},{PACKAGE_NAMESPACE}" {source.signer}\n')
    return path


def verify(source: Source, data: bytes, signature: bytes | None, namespace: str) -> str | None:
    from core.backend.platform.signatures import verify as ssh_verify

    if not signature:
        return None
    with tempfile.TemporaryDirectory() as folder:
        return ssh_verify(data, signature, namespace, _allowed_file(source, folder))


def _cache_key(source: Source) -> str:
    raw = json.dumps([source.id, source.kind, source.url, source.forge, source.require_signature, source.signer])
    return "store:source:" + hashlib.sha256(raw.encode()).hexdigest()[:24]


def _forget_cache(source: Source) -> None:
    cache.delete(_cache_key(source))


@dataclass
class Loaded:
    packages: list[dict]
    signed: bool
    error: str = ""


def load(source: Source, refresh: bool = False) -> Loaded:
    """Die Module einer Quelle, zehn Minuten zwischengespeichert. Wirft `SourceError`."""
    key = _cache_key(source)
    if not refresh:
        cached = cache.get(key)
        if cached is not None:
            return Loaded(**cached)
    if source.operator:
        packages = catalog.load(refresh=refresh)
        loaded = Loaded([p for p in packages if p["kind"] == "module"], catalog.signer() is not None)
    elif source.kind == "catalog":
        loaded = _load_catalog(source)
    else:
        loaded = _load_git(source)
    cache.set(key, {"packages": loaded.packages, "signed": loaded.signed}, CACHE_SECONDS)
    return loaded


def _load_catalog(source: Source) -> Loaded:
    raw = _fetch(source.url, limit=MAX_CATALOG_BYTES, purpose="store.source.catalog")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise SourceError(tr("Der Katalog ist kein gültiges JSON.")) from exc
    packages = catalog.validate(data)
    signature = _fetch(source.url + ".sig", limit=MAX_SMALL_BYTES, purpose="store.source.catalog", missing_ok=True)
    signed = verify(source, raw, signature, catalog.SIGNATURE_NAMESPACE) is not None
    if source.require_signature and not signed:
        raise SourceError(tr("Der Katalog ist nicht gültig signiert - diese Quelle verlangt eine Signatur."))
    return Loaded([p for p in packages if p["kind"] == "module"], signed)


# --- Git -----------------------------------------------------------------------------------------


def _repo(source: Source) -> tuple[str, str]:
    """Host und Pfad (`owner/repo`, bei GitLab auch mit Untergruppen)."""
    parts = urlsplit(source.url)
    return parts.netloc, parts.path.strip("/")


def tags_url(source: Source) -> str:
    host, path = _repo(source)
    if source.forge == "github":
        return f"https://api.github.com/repos/{path}/tags?per_page=100"
    if source.forge == "gitlab":
        return f"https://{host}/api/v4/projects/{quote(path, safe='')}/repository/tags?per_page=100"
    return f"https://{host}/api/v1/repos/{path}/tags?limit=50"


def raw_url(source: Source, tag: str, file: str = "module.json") -> str:
    host, path = _repo(source)
    tag = quote(tag, safe="")
    if source.forge == "github":
        return f"https://raw.githubusercontent.com/{path}/{tag}/{file}"
    if source.forge == "gitlab":
        return f"https://{host}/{path}/-/raw/{tag}/{file}"
    return f"https://{host}/{path}/raw/tag/{tag}/{file}"


def archive_url(source: Source, tag: str) -> str:
    host, path = _repo(source)
    tag = quote(tag, safe="")
    if source.forge == "github":
        return f"https://codeload.github.com/{path}/zip/refs/tags/{tag}"
    if source.forge == "gitlab":
        return f"https://{host}/{path}/-/archive/{tag}/{path.rsplit('/', 1)[-1]}-{tag}.zip"
    return f"https://{host}/{path}/archive/{tag}.zip"


def version_tags(names: list) -> list[tuple[str, str]]:
    """Tags, die Versionen sind (`v1.2.3`, `1.2.3-beta.1`), neueste zuerst: [(version, tag)]."""
    found = {}
    for name in names:
        match = TAG.fullmatch(name) if isinstance(name, str) else None
        if match:
            found.setdefault(match.group(1), name)
    return sorted(found.items(), key=lambda item: version_key(item[0]), reverse=True)


def _load_git(source: Source) -> Loaded:
    raw = _fetch(tags_url(source), limit=MAX_CATALOG_BYTES, purpose="store.source.git")
    try:
        names = [t.get("name") for t in json.loads(raw) if isinstance(t, dict)]
    except (ValueError, TypeError, AttributeError) as exc:
        raise SourceError(tr("Die Liste der Tags ist kein gültiges JSON.")) from exc
    tags = version_tags(names)[:MAX_TAGS]
    if not tags:
        raise SourceError(tr("Das Repository hat keine Tags der Form v1.2.3."))
    versions, manifest = [], None
    for version, tag in tags:
        try:
            data = json.loads(_fetch(raw_url(source, tag), limit=MAX_SMALL_BYTES, purpose="store.source.git"))
            check_name(data.get("name"))
        except (SourceError, ValueError, AttributeError, ActivationError):
            continue  # ein Tag ohne lesbare module.json wird nicht angeboten
        if manifest and data["name"] != manifest["name"]:
            continue  # ein Repository, ein Modul
        manifest = manifest or data
        stage = data.get("stage") if data.get("stage") in ("alpha", "beta") else "release"
        if "-" in version:
            stage = version.split("-", 1)[1].split(".")[0]
        versions.append({
            "version": version, "tag": tag, "stage": stage,
            "requires_core": str(data.get("requires_core") or ""),
            "depends_on": [d for d in data.get("depends_on") or [] if isinstance(d, str)],
            "permissions": [p for p in data.get("permissions") or [] if isinstance(p, str)],
            "tested_core": str(data.get("tested_core") or ""),
            "url": archive_url(source, tag), "changes": "",
        })
    if not manifest:
        raise SourceError(tr("In den Tags des Repositorys steht keine lesbare module.json."))
    for v in versions:
        try:
            satisfies("0.0.0", v["requires_core"])
            if v["tested_core"]:
                parse_version(v["tested_core"])
        except ActivationError as exc:
            raise SourceError(tr("Tag {tag}: {exc}", tag=v["tag"], exc=exc)) from exc
    pkg = {"kind": "module", "name": manifest["name"], "label": str(manifest.get("label") or manifest["name"])[:80],
           "summary": str(manifest.get("description") or "")[:400],
           "label_en": str(manifest.get("label_en") or "")[:80], "summary_en": str(manifest.get("description_en") or "")[:400],
           "homepage": source.url, "versions": versions}
    # Ob ein Tag signiert ist, zeigt erst das Paket - verlangt die Quelle es, prueft der Download.
    return Loaded([pkg], source.require_signature)


def _skipped(rel: str) -> bool:
    parts = PurePosixPath(rel).parts
    return (not parts or any(p.startswith(".") or p in SKIP_PARTS for p in parts) or rel.endswith(".pyc")
            or parts[0] == "server")


def content_manifest(files: dict[str, bytes]) -> bytes:
    """
    Die Inhaltsliste eines Pakets: je Datei `<sha256>  <pfad>`, sortiert nach den Bytes des Pfads -
    gleich fuer jedes Archiv mit denselben Dateien (Hosts packen verschieden). Dieselbe Rechnung
    macht `core/tools/package-module.mjs`; signiert wird diese Liste.
    """
    lines = [f"{hashlib.sha256(data).hexdigest()}  {path}\n" for path, data in
             sorted(files.items(), key=lambda item: item[0].encode())]
    return "".join(lines).encode()


def repack(raw: bytes) -> tuple[bytes, bytes, bytes | None]:
    """
    Das Archiv eines Tags zu einem Paket: pruefen, bevor etwas gelesen wird; der eine Ordner darin
    ist die Wurzel; ohne versteckte Dateien neu gepackt. Gibt Paket, Inhaltsliste und Signatur zurueck.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise SourceError(tr("Das Archiv des Tags ist kein ZIP.")) from exc
    try:
        check_archive(archive, archive_bytes=len(raw), was=tr("Das Archiv des Tags"))
    except ManifestError as exc:
        raise SourceError(str(exc)) from exc
    infos = archive.infolist()
    tops = {i.filename.replace("\\", "/").split("/", 1)[0] for i in infos}
    if len(tops) != 1:
        raise SourceError(tr("Das Archiv des Tags hat nicht genau einen Ordner."))
    prefix = tops.pop() + "/"
    files: dict[str, bytes] = {}
    signature = None
    for info in infos:
        name = info.filename.replace("\\", "/")
        if info.is_dir() or not name.startswith(prefix):
            continue
        rel = name[len(prefix):]
        if rel == SIGNATURE_PATH:
            signature = archive.read(info)[:MAX_SMALL_BYTES]
            continue
        if _skipped(rel):
            continue
        files[rel] = archive.read(info)
    if "module.json" not in files:
        raise SourceError(tr("Im Tag fehlt module.json an der Wurzel des Repositorys."))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as package:
        for rel in sorted(files, key=lambda p: p.encode()):
            info = zipfile.ZipInfo(rel, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            package.writestr(info, files[rel])
    return out.getvalue(), content_manifest(files), signature


@dataclass
class Fetched:
    """Ein geladenes, gepruefetes Paket - fertig fuer den Installer."""

    content: bytes
    #: Nach dem Einreihen merken (Git: Inhaltspruefsumme des Tags) - oder nichts.
    tag: str = ""
    digest: str = ""


def download(source: Source, version: dict) -> Fetched:
    """Das Paket einer Version holen und pruefen. Wirft `SourceError` (oder `CatalogError`)."""
    if source.operator:
        return Fetched(catalog.download(version))
    if source.kind == "catalog":
        url = urljoin(source.url, version["url"])
        content = _fetch(url, limit=MAX_ARCHIVE_BYTES, purpose="store.source.package")
        if hashlib.sha256(content).hexdigest() != version["sha256"]:
            raise SourceError(tr("Die Prüfsumme des Pakets stimmt nicht mit dem Katalog überein - es wird nicht installiert."))
        if source.require_signature:
            load(source, refresh=True)  # die Pruefsumme gilt nur aus einem gerade gueltig signierten Katalog
        return Fetched(content)
    tag = str(version.get("tag") or "")
    if not TAG.fullmatch(tag):
        raise SourceError(tr("Keine Version aus einem Tag."))
    raw = _fetch(archive_url(source, tag), limit=MAX_ARCHIVE_BYTES, purpose="store.source.package")
    content, manifest, signature = repack(raw)
    digest = hashlib.sha256(manifest).hexdigest()
    known = source.pins.get(tag)
    if known and known != digest:
        raise SourceError(tr("Der Tag {tag} hat sich seit dem ersten Einspielen geändert - es wird nicht installiert.", tag=tag))
    if source.require_signature and verify(source, manifest, signature, PACKAGE_NAMESPACE) is None:
        raise SourceError(tr("Der Tag {tag} ist nicht gültig signiert ({path}) - diese Quelle verlangt eine Signatur.",
                             tag=tag, path=SIGNATURE_PATH))
    return Fetched(content, tag, digest)
