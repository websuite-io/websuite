"""
Das Format `katalog.json` - und der Katalog des Betreibers.

Ein Katalog nennt jedes Paket mit Beschreibung, Symbol, Screenshots und seinen
Versionen, jede mit Download-Adresse und SHA-256. Seit Core 1.3.9 (ein Repository)
stehen darin nur noch **Community-Module**: die Module der WebSuite kommen mit
ihrem Update, ein Eintrag mit ihrem Namen wird nicht angeboten. Kataloge kommen
aus den Quellen des Store (`sources.py`); dieser hier ist der des Betreibers,
dessen Adresse in der Umgebung steht:

- ``MODULSTACK_STORE_CATALOG`` - ``https://…/katalog.json`` oder ein Pfad auf dem
  Server (zum Entwickeln und fuer Server ohne Netz)
- ``MODULSTACK_FORGEJO_TOKEN`` - Lese-Token fuer private Repositories; er geht
  nur an den Rechner, von dem auch der Katalog kommt

Ohne Katalog zeigt der Store, was installiert ist - und sagt, dass es keinen gibt.

Format (``catalog: 1``)::

    {"catalog": 1, "channel": "workspace", "packages": [
      {"kind": "module", "name": "ticket", "label": "Ticket", "summary": "…",
       "description": "…", "icon": "Ticket", "category": "Zusammenarbeit",
       "author": "…", "homepage": "…", "screenshots": ["…"], "featured": true,
       "versions": [{"version": "0.1.0", "requires_core": ">=1.0.2,<2.0",
                     "depends_on": [], "permissions": ["db"],
                     "url": "ticket-0.1.0.zip", "sha256": "…", "changes": "…"}]},
      …
    ]}

Ein Modul nennt die Erweiterungen, die es mitbringt, unter ``"extensions": ["Frappe CRM"]``.
Eintraege mit ``"kind": "extension"`` liest der Katalog noch (aeltere Kataloge); der Store zeigt
und installiert sie nicht mehr - Erweiterungen kommen mit ihrem Modul.

Eine relative ``url`` gilt relativ zum Katalog.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from django.core.cache import cache

from core.backend.outbound import OutboundError, request as outbound
from core.backend.registry.activation import VERSION, STAGES, ActivationError, check_name, parse_version, satisfies, version_key
from core.backend.i18n import tr

CACHE_KEY = "store:catalog"
CACHE_SECONDS = 600
SHA256 = re.compile(r"^[0-9a-f]{64}$")
KINDS = ("module", "extension")


class CatalogError(Exception):
    """Ein Satz fuer die Oberflaeche."""


def source() -> str:
    return os.environ.get("MODULSTACK_STORE_CATALOG", "").strip()


def is_remote(location: str) -> bool:
    return location.startswith(("https://", "http://"))


def _headers(url: str) -> dict:
    """Der Token nur fuer den Rechner, von dem der Katalog kommt - nie fuer fremde."""
    token = os.environ.get("MODULSTACK_FORGEJO_TOKEN", "").strip()
    catalog = source()
    if token and is_remote(catalog) and urlsplit(url).hostname == urlsplit(catalog).hostname:
        return {"Authorization": f"token {token}"}
    return {}


def _secure(location: str) -> None:
    """
    Katalog und Pakete nur ueber https - `http://` nur von dieser Maschine. Die Pruefsumme steht im
    Katalog selbst; wer im Netz dazwischen saesse, tauschte beides (Sicherheits-Review 21.10.2026).
    """
    if location.startswith("http://") and urlsplit(location).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise CatalogError(tr("Katalog und Pakete nur über https:// (http:// nur von diesem Rechner)."))


def _read(location: str) -> bytes:
    if is_remote(location):
        _secure(location)
        try:
            return outbound("GET", location, headers=_headers(location), purpose="store.catalog", timeout=60).content
        except OutboundError as exc:
            raise CatalogError(tr("Der Katalog ist nicht erreichbar ({exc}).", exc=exc)) from exc
    try:
        return Path(location).read_bytes()
    except OSError as exc:
        raise CatalogError(tr("Der Katalog {location} ist nicht lesbar ({strerror}).", location=repr(location), strerror=exc.strerror)) from exc


def resolve(url: str) -> str:
    """Eine Adresse im Katalog - relativ zum Katalog, wenn sie relativ ist."""
    if is_remote(url) or url.startswith("/"):
        return url
    base = source()
    if is_remote(base):
        return urljoin(base, url)
    return str(Path(base).parent / url)


def validate(data) -> list[dict]:
    """Den Katalog pruefen - ein kaputter Eintrag macht den ganzen Katalog ungueltig."""
    if not isinstance(data, dict) or data.get("catalog") != 1:
        raise CatalogError(tr("Das ist kein Katalog der Form 1 ('catalog': 1)."))
    packages = data.get("packages")
    if not isinstance(packages, list):
        raise CatalogError(tr("Dem Katalog fehlt 'packages'."))
    seen = set()
    for pkg in packages:
        where = f"Katalog, Paket {pkg.get('name') if isinstance(pkg, dict) else '?'!r}"
        if not isinstance(pkg, dict) or pkg.get("kind") not in KINDS:
            raise CatalogError(tr("{where}: 'kind' muss 'module' oder 'extension' sein.", where=where))
        try:
            check_name(pkg.get("name"))
            if pkg["kind"] == "extension":
                check_name(pkg.get("module"))
        except ActivationError as exc:
            raise CatalogError(tr("{where}: {exc}", where=where, exc=exc)) from exc
        key = package_key(pkg)
        if key in seen:
            raise CatalogError(tr("{where}: steht doppelt im Katalog.", where=where))
        seen.add(key)
        versions = pkg.get("versions")
        if not isinstance(versions, list) or not versions:
            raise CatalogError(tr("{where}: keine Versionen.", where=where))
        for v in versions:
            if not isinstance(v, dict) or not VERSION.fullmatch(str(v.get("version", ""))) \
                    or str(v.get("version", "")).count(".") < 2:
                raise CatalogError(tr("{where}: eine Version ohne 'version' der Form 1.2.3 (oder 1.2.3-beta.4).", where=where))
            if not isinstance(v.get("url"), str) or not SHA256.match(str(v.get("sha256", ""))):
                raise CatalogError(tr("{where} {value}: 'url' und 'sha256' (64 Hex-Zeichen) sind Pflicht.", where=where, value=v.get('version')))
            try:
                satisfies("0.0.0", str(v.get("requires_core", "")))
                if v.get("requires_module"):
                    satisfies("0.0.0", str(v["requires_module"]))
                for key in ("tested_core", "tested_module"):
                    if v.get(key):
                        parse_version(str(v[key]))
                if v.get("stage", "release") not in STAGES:
                    raise ActivationError(tr("'stage' muss {value} sein.", value=' oder '.join(map(repr, STAGES))))
            except ActivationError as exc:
                raise CatalogError(tr("{where} {value}: {exc}", where=where, value=v.get('version'), exc=exc)) from exc
    return packages


#: Zweck der Signatur (`namespaces` in `core/keys/allowed_signers`) - eine Signatur fuer etwas
#: anderes gilt hier nicht.
SIGNATURE_NAMESPACE = "modulstack-katalog"


def _signature(location: str) -> bytes:
    """`<katalog>.sig` daneben - fehlt sie, ist der Katalog nicht signiert."""
    try:
        return _read(location + ".sig")
    except CatalogError:
        return b""


def require_signature() -> bool:
    """`MODULSTACK_STORE_REQUIRE_SIGNATURE=1`: ein Katalog ohne gueltige Signatur gilt gar nicht."""
    return os.environ.get("MODULSTACK_STORE_REQUIRE_SIGNATURE", "").strip() in ("1", "true", "yes")


def load(refresh: bool = False) -> list[dict]:
    """Die Pakete des Katalogs - zehn Minuten zwischengespeichert. Ohne Katalog: leer."""
    from core.backend.platform.signatures import verify

    location = source()
    if not location:
        return []
    if not refresh:
        cached = cache.get(CACHE_KEY)
        if cached is not None:
            return cached
    raw = _read(location)
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise CatalogError(tr("Der Katalog ist kein gültiges JSON: {exc}", exc=exc)) from exc
    packages = validate(data)
    # Signiert ist er, wenn ein vertrauter Schluessel genau diese Bytes unterschrieben hat - dann
    # gelten auch die Pruefsummen darin (Einzel-Updates, Stufe 7).
    signer = verify(raw, _signature(location), SIGNATURE_NAMESPACE)
    if signer is None and require_signature():
        raise CatalogError(tr("Der Katalog ist nicht gültig signiert - dieser Server verlangt eine Signatur."))
    cache.set(CACHE_KEY, packages, CACHE_SECONDS)
    cache.set(CACHE_KEY + ":signer", signer or "", CACHE_SECONDS)
    return packages


def signer() -> str | None:
    """Wer den zuletzt geladenen Katalog signiert hat - `None`: nicht (gueltig) signiert."""
    load()
    return cache.get(CACHE_KEY + ":signer") or None


#: Arten der Zeilen „Neu in dieser Version“ - dieselben wie in `neu.json` (`core/tools/mkdocs_hooks.py`).
NEWS_KINDS = {"new", "changed", "fixed", "security"}


def news(version: dict) -> list[dict]:
    """
    Was neu ist in einer Version (`news` im Katalog, vom Herausgeber des Katalogs). Nur bekannte Arten und kurzer Text - die Oberflaeche zeigt es als Text, nie als HTML.
    """
    raw = version.get("news")
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw[:30]:
        if isinstance(item, dict) and item.get("kind") in NEWS_KINDS and isinstance(item.get("text"), str):
            text = item["text"].strip()[:400]
            if text:
                out.append({"kind": item["kind"], "text": text})
    return out


def package_key(pkg: dict) -> str:
    """`crm` oder `dashboard.zitat` - wie im Installer und in `modules.json`."""
    return pkg["name"] if pkg["kind"] == "module" else f"{pkg['module']}.{pkg['name']}"


def _vkey(version: str) -> tuple[int, ...]:
    """Sortieren mit Stufe: `0.7.0-beta.2` < `0.7.0`."""
    return version_key(version)


def in_channel(stage: str | None, channel: str) -> bool:
    """Ein Kanal enthaelt seine Stufe und alle stabileren - im Kanal Beta zaehlt auch Release."""
    order = ("alpha", "beta", "release")
    return order.index(stage if stage in order else "release") >= order.index(channel if channel in order else "release")


def best_version(pkg: dict, core_version: str, module_versions: dict[str, str], channel: str = "release") -> dict | None:
    """Die neueste Fassung im Kanal, die zu diesem Core (und bei Erweiterungen zu ihrem Modul) passt."""
    fitting = []
    for v in pkg["versions"]:
        if not in_channel(v.get("stage"), channel):
            continue
        if not satisfies(core_version, v.get("requires_core") or ">=0.0.0"):
            continue
        if pkg["kind"] == "extension":
            # Ohne ihr Modul passt keine Fassung einer Erweiterung.
            have = module_versions.get(pkg["module"])
            if have is None or (v.get("requires_module") and not satisfies(have, v["requires_module"])):
                continue
        fitting.append(v)
    return max(fitting, key=lambda v: _vkey(v["version"])) if fitting else None


def download(version: dict) -> bytes:
    """Das Paket laden und gegen die SHA-256 im Katalog pruefen - sonst nichts davon behalten."""
    url = resolve(version["url"])
    if is_remote(url):
        _secure(url)
        try:
            content = outbound("GET", url, headers=_headers(url), purpose="store.package", timeout=120).content
        except OutboundError as exc:
            raise CatalogError(tr("Das Paket ist nicht erreichbar ({exc}).", exc=exc)) from exc
    else:
        if is_remote(source()):
            # Ein Katalog aus dem Netz darf keine Datei auf diesem Server nennen.
            raise CatalogError(tr("Ein Katalog aus dem Netz darf nur Pakete aus dem Netz nennen."))
        try:
            content = Path(url).read_bytes()
        except OSError as exc:
            raise CatalogError(tr("Das Paket {url} ist nicht lesbar ({strerror}).", url=repr(url), strerror=exc.strerror)) from exc
    digest = hashlib.sha256(content).hexdigest()
    if digest != version["sha256"]:
        raise CatalogError(
            tr("Die Prüfsumme des Pakets stimmt nicht mit dem Katalog überein - es wird nicht installiert.")
        )
    return content
