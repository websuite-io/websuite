"""
Was der Store zeigt und was er installiert (Store 0.2, Core 1.3.9 - ein Repository).

| Endpunkt | wer |
|---|---|
| `GET /catalog` - eingebaute Module, Community-Module aus den Quellen, Installiertes | alle Angemeldeten |
| `POST /install` - `{"key": "kunde", "source": "s-1a2b3c4d"}` installieren oder aktualisieren | Administratoren, frisch angemeldet |
| `POST /builtin/{name}/setup` - ein eingebautes Modul wieder einrichten | Administratoren, frisch angemeldet |
| `GET/POST /sources`, `PUT/DELETE /sources/{id}` - Community-Quellen | Administratoren; aendern frisch angemeldet |
| `GET/POST /updates`, `PUT /channel/{key}` - Updates und Kanal der Community-Module | Administratoren |

**Eingebaut** ist, was das Produkt ausliefert (`Product.shipped`): es kommt mit dem Update der WebSuite,
der Store laedt es nie. **Community** ist alles andere - aus einer Quelle (`sources.py`) oder
hochgeladen. Die Adresse eines Pakets und seine Pruefsumme kommen **aus der Quelle**, nie aus der
Anfrage: der Browser nennt nur, was er haben will. Geladen, geprueft und dann an den Installer des Core
gereicht (`enqueue_package`), wie ein hochgeladenes Paket. Der Router ist `session_only`: kein
API-Schluessel erreicht ihn, eine Demo schreibt hier nichts.
"""

from django.conf import settings
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from core.backend.installer import kept
from core.backend.registry.activation import ActivationError, STAGES, core_version, read_module, untested
from core.backend.registry.state import disabled_modules, listed_extensions

from . import catalog, sources

router = Router(auth=django_auth)


def require_admin(request, what: str) -> None:
    if not request.user.is_staff:
        raise HttpError(403, what)


def _origin(name: str) -> dict:
    """Woher ein installiertes Modul kam - eingebaut, aus einer Quelle, hochgeladen."""
    if name in settings.PRODUCT.shipped:
        return {"kind": "builtin"}
    entry = kept.entries(settings.DATA_DIR).get(name)
    if entry is None:
        return {"kind": "unknown"}
    origin = entry.get("origin")
    # Vor Store 0.2 kam alles aus dem Katalog des Betreibers - ohne vermerkte Herkunft gilt er.
    return dict(origin) if isinstance(origin, dict) else {"kind": "env", "source": "env"}


def _installed() -> dict[str, dict]:
    """Was laeuft, mit Version, Name, Art und Herkunft - Module und Erweiterungen."""
    off = disabled_modules(settings.DATA_DIR)
    out: dict[str, dict] = {}
    for spec in settings.PRODUCT.modules:
        out[spec.name] = {"kind": "module", "version": spec.version, "label": spec.label or spec.name,
                          "label_en": spec.label_en,
                          "stage": spec.stage, "tested_core": spec.tested_core,
                          "enabled": spec.name not in off, "module": None,
                          "removable": spec.name not in settings.PRODUCT.required,
                          "builtin": spec.name in settings.PRODUCT.shipped, "origin": _origin(spec.name),
                          "extensions": [e["label"] or e["name"] for e in listed_extensions(spec.name)]}
        for ext in listed_extensions(spec.name):
            out[ext["id"]] = {"kind": "extension", "version": ext["version"], "label": ext["label"] or ext["name"],
                              "label_en": ext.get("label_en", ""), "summary_en": ext.get("summary_en", ""),
                              "stage": ext.get("stage", "release"), "tested_core": ext.get("tested_core", ""),
                              "summary": ext.get("summary", ""), "enabled": ext["id"] not in off and spec.name not in off,
                              "module": spec.name}
    return out


def _stage(value) -> str:
    """`alpha`, `beta` oder `release` - Unbekanntes zaehlt als Release."""
    return value if value in STAGES else "release"


def _channel(key: str, installed: dict) -> tuple[str, bool]:
    """Der Kanal eines Pakets und ob er vom Server abweicht - Erweiterungen folgen ihrem Modul."""
    from core.backend.platform.channels import stage_for
    from core.backend.platform.update_state import module_channels, preferences

    module = (installed.get(key) or {}).get("module") or key.split(".")[0]
    own = module_channels().get(module)
    # Fuer Module ist der Kanal ihre Stufe - der des Servers (`business`) heisst hier `beta`.
    return own or stage_for(preferences()["channel"]), bool(own)


def _builtin_item(name: str, have: dict | None, kern: str) -> dict:
    """Ein Modul der WebSuite: kommt mit ihrem Update, hier nur Ein/Aus - oder wieder einrichten."""
    if have:
        label, label_en, version, stage, tested = (have["label"], have.get("label_en", ""), have["version"],
                                                   have.get("stage", "release"), have.get("tested_core", ""))
    else:
        try:
            spec = read_module(name)
        except ActivationError:
            return {}
        label, label_en, version, stage, tested = spec.label or name, spec.label_en, spec.version, spec.stage, spec.tested_core
    return {
        "key": name, "kind": "module", "label": label, "label_en": label_en, "summary": "", "summary_en": "",
        "version": version, "installedVersion": version if have else None, "state": "installed" if have else "available",
        "enabled": have["enabled"] if have else None, "removable": have.get("removable", True) if have else True,
        "stage": _stage(stage), "extensions": have.get("extensions", []) if have else [],
        "testedCore": tested, "untested": untested(kern, tested), "builtin": True, "community": False,
        "origin": {"kind": "builtin"}, "inCatalog": False, "source": None,
    }


def _item(pkg: dict | None, key: str, installed: dict, kern: str, versions: dict[str, str],
          source: sources.Source | None) -> dict:
    """Ein Community-Modul - aus einer Quelle, dem Installierten oder beidem."""
    have = installed.get(key)
    channel, own_channel = _channel(key, installed)
    origin = source.origin() if source else (have or {}).get("origin") or {"kind": "unknown"}
    if pkg is None:
        # Installiert, aber in keiner Quelle - hochgeladen, oder die Quelle ist entfernt.
        return {
            "key": key, "kind": have["kind"], "label": have["label"], "summary": have.get("summary", ""),
            "label_en": have.get("label_en", ""), "summary_en": have.get("summary_en", ""),
            "version": have["version"], "installedVersion": have["version"], "state": "installed",
            "extends": have["module"], "enabled": have["enabled"], "inCatalog": False,
            "removable": have.get("removable", True), "stage": have.get("stage", "release"),
            "extensions": have.get("extensions", []),
            "testedCore": have.get("tested_core", ""), "untested": untested(kern, have.get("tested_core", "")),
            "channel": channel, "ownChannel": own_channel, "builtin": False, "community": True,
            "origin": origin, "source": None,
        }
    best = catalog.best_version(pkg, kern, versions, channel)
    item = {
        "key": key, "kind": pkg["kind"], "label": pkg.get("label") or pkg["name"],
        "summary": pkg.get("summary", ""), "description": pkg.get("description", ""),
        # Englisch daneben, wo der Katalog es nennt - die Oberflaeche waehlt nach Sprache (Core 1.3.2).
        "label_en": pkg.get("label_en", ""), "summary_en": pkg.get("summary_en", ""),
        "description_en": pkg.get("description_en", ""),
        "icon": pkg.get("icon"), "category": pkg.get("category"), "author": pkg.get("author"),
        "homepage": pkg.get("homepage"), "screenshots": pkg.get("screenshots") or [],
        "featured": bool(pkg.get("featured")), "extends": pkg.get("module"),
        "installedVersion": have["version"] if have else None, "enabled": have["enabled"] if have else None,
        "inCatalog": True, "removable": have.get("removable", True) if have else True,
        "channel": channel, "ownChannel": own_channel, "builtin": False, "community": True,
        "origin": origin, "source": source.id if source else None,
        # Was das Modul mitbringt: installiert die echten, sonst was der Katalog nennt.
        "extensions": have.get("extensions", []) if have else [str(e) for e in pkg.get("extensions") or []],
    }
    newest = max(pkg["versions"], key=lambda v: catalog._vkey(v["version"]))
    shown = best or newest
    item.update(version=shown["version"], permissions=shown.get("permissions") or [],
                changes=shown.get("changes", ""), news=catalog.news(shown), requirements=[],
                # Beta ist die Fassung, die man bekäme - oder, ohne Angabe im Katalog, die installierte.
                stage=_stage(shown.get("stage", (have or {}).get("stage"))))
    tested = str(shown.get("tested_core") or (have or {}).get("tested_core") or "")
    item.update(testedCore=tested, untested=untested(kern, tested))
    deps = shown.get("depends_on") or []
    if deps:
        item["requirements"].append("braucht " + ", ".join(deps))

    if have:
        newer = best and catalog._vkey(best["version"]) > catalog._vkey(have["version"])
        item["state"] = "update" if newer else "installed"
        return item
    if best is None:
        item["state"] = "blocked"
        item["blocker"] = f"Passt nicht zu diesem Core ({kern})."
        return item
    missing = [d for d in deps if d not in versions]
    if missing:
        item["state"] = "blocked"
        item["blocker"] = f"Braucht zuerst: {', '.join(missing)}."
        return item
    item["state"] = "available"
    return item


def offers(refresh: bool = False) -> tuple[list[tuple[sources.Source, dict]], list[str], dict[str, bool]]:
    """
    Was die Quellen anbieten: [(Quelle, Paket)], Probleme je Quelle und ob sie signiert ist. Ein Name
    der WebSuite wird nie angeboten - der Baum gewinnt; doppelte Namen nimmt die erste Quelle.
    """
    shipped = settings.PRODUCT.shipped
    found, problems, signed, seen = [], [], {}, set()
    for source in sources.all_sources():
        try:
            loaded = sources.load(source, refresh=refresh)
        except catalog.CatalogError as exc:
            problems.append(f"{source.label or sources.display(source.url)}: {exc}")
            continue
        signed[source.id] = loaded.signed
        for pkg in loaded.packages:
            if pkg["name"] in shipped:
                continue
            if pkg["name"] in seen:
                continue
            seen.add(pkg["name"])
            found.append((source, pkg))
    return found, problems, signed


def _offer_for(key: str, installed: dict, wanted_source: str = "", refresh: bool = False):
    """
    Quelle und Paket fuer ein Modul. Installiert: nur aus der Quelle, aus der es kam - ein gleicher Name
    in einer anderen Quelle ist ein anderes Projekt, und Hochgeladenes aktualisiert sich nie von selbst.
    Neu: die gewuenschte Quelle, sonst die erste, die es anbietet.
    """
    found, _, _ = offers(refresh)
    if key in installed:
        came = (installed[key].get("origin") or {}).get("source")
        return next(((s, p) for s, p in found if p["name"] == key and s.id == came), (None, None)) if came else (None, None)
    if wanted_source:
        source = sources.get(wanted_source)
        if source is None or key in settings.PRODUCT.shipped:
            return None, None
        try:
            pkg = next((p for p in sources.load(source, refresh=refresh).packages if p["name"] == key), None)
        except catalog.CatalogError:
            pkg = None
        return (source, pkg) if pkg else (None, None)
    return next(((s, p) for s, p in found if p["name"] == key), (None, None))


@router.get("/catalog")
def get_catalog(request, refresh: bool = False):
    """
    Module und Apps - keine Erweiterungen. Die kommen mit ihrem Modul und stehen in dessen
    Einstellungen (`docs/konzept/erweiterungen.md`); hier nennt ein Modul sie nur (`extensions`).
    """
    installed = _installed()
    versions = {k: v["version"] for k, v in installed.items()}
    kern = core_version()
    items, keys = [], set()
    for name in sorted(settings.PRODUCT.shipped):
        item = _builtin_item(name, installed.get(name), kern)
        if item:
            items.append(item)
            keys.add(name)
    found, problems, signed = offers(refresh=refresh and request.user.is_staff)
    for source, pkg in found:
        have = installed.get(pkg["name"])
        if have and (have.get("origin") or {}).get("source") != source.id:
            continue  # installiert aus anderer Herkunft - es steht unten als Installiertes
        keys.add(pkg["name"])
        items.append(_item(pkg, pkg["name"], installed, kern, versions, source))
    for key, have in installed.items():
        if key not in keys and have["kind"] == "module":
            items.append(_item(None, key, installed, kern, versions, None))
    env = sources.operator_source()
    return {
        "items": items,
        "core": kern,
        "configured": bool(sources.all_sources()),
        # Gueltig signiert? Nur dann spielt der Server nachts von selbst ein (Einzel-Updates, Stufe 7).
        "signed": bool(env) and bool(signed.get("env")),
        # Gibt es die Quelle des Betreibers (`MODULSTACK_STORE_CATALOG`)? Nur fuer sie gilt der Hinweis „nicht signiert“.
        "operator": bool(env) and "env" in signed,
        # Was an den Quellen klemmt, sieht nur ein Administrator - die Saetze nennen Rechner und Adressen.
        "error": "\n".join(problems) if request.user.is_staff else "",
        "problems": problems if request.user.is_staff else [],
        "can_manage": bool(request.user.is_staff),
    }


@router.get("/updates")
def list_updates(request):
    """Welche Community-Module eine neuere Fassung im Kanal haben - und die Warteschlange."""
    from . import updates

    require_admin(request, tr("Updates sieht nur ein Administrator."))
    try:
        found = updates.available()
    except catalog.CatalogError as exc:
        return {"updates": [], "error": str(exc), **updates.state()}
    return {"updates": found, "error": "", **updates.state()}


@router.post("/updates")
def start_updates(request, body: dict = Body(...)):
    """
    Updates einreihen und das erste gleich starten: `{"keys": ["kunde"]}` oder `{"all": true}`.
    Installiert Code - nur Administratoren, frisch angemeldet.
    """
    from . import updates

    require_admin(request, tr("Aktualisieren darf nur ein Administrator."))
    require_recent_login(request)
    try:
        keys = [u["key"] for u in updates.available()] if body.get("all") is True else \
            [str(k) for k in body.get("keys") or [] if isinstance(k, str)]
        updates.enqueue(keys)
    except catalog.CatalogError as exc:
        raise HttpError(503, str(exc)) from exc
    updates.run_queue()
    return {"updates": updates.available(), "error": "", **updates.state()}


@router.put("/channel/{key}")
def set_channel(request, key: str, body: dict = Body(...)):
    """
    Den Kanal eines Community-Moduls aendern: `{"channel": "beta"}`, `null` folgt wieder dem Server.
    Module der WebSuite haben keinen eigenen Kanal - sie kommen mit ihrem Update.
    """
    from core.backend.platform import channels
    from core.backend.platform.update_state import set_module_channel

    require_admin(request, tr("Den Kanal eines Moduls aendert nur ein Administrator."))
    require_recent_login(request)
    if key not in {s.name for s in settings.PRODUCT.modules}:
        raise HttpError(404, tr("{key} ist kein installiertes Modul.", key=repr(key)))
    if key in settings.PRODUCT.shipped:
        raise HttpError(409, tr("{key} gehört zur WebSuite und kommt mit ihrem Update - ohne eigenen Kanal.", key=key))
    channel = body.get("channel") or None
    if channel is not None and channels.stage_for(channel) is None:
        raise HttpError(400, tr("Unbekannter Kanal."))
    set_module_channel(key, channel)
    installed = _installed()
    return {"key": key, "channel": _channel(key, installed)[0], "ownChannel": channel is not None}


def install_from(source: sources.Source, pkg: dict, version: dict, kind: str, key: str) -> dict:
    """Holen, pruefen, einreihen - derselbe Weg fuer Hand, Warteschlange und nachts."""
    from core.backend.platform.modules_api import enqueue_package

    fetched = sources.download(source, version)
    job = enqueue_package(kind, [fetched.content], module=key if kind == "update" else "",
                          options={"origin": {**source.origin(), "version": version["version"]}})
    if fetched.tag:
        sources.pin(source, fetched.tag, fetched.digest)
    return job


@router.post("/install")
def install(request, body: dict = Body(...)):
    """Installieren oder aktualisieren - je nachdem, ob es schon da ist."""
    require_admin(request, tr("Installieren darf nur ein Administrator."))
    require_recent_login(request)
    key = str(body.get("key") or "")
    if key in settings.PRODUCT.shipped:
        raise HttpError(409, tr("{key} gehört zur WebSuite und kommt mit ihrem Update.", key=key))
    if "." in key:
        raise HttpError(409, tr("{key} ist eine Erweiterung - sie kommt mit ihrem Modul {module} "
                                "und wird in dessen Einstellungen geschaltet.", key=key, module=key.split(".")[0]))
    installed = _installed()
    source, pkg = _offer_for(key, installed, str(body.get("source") or ""))
    if pkg is None:
        raise HttpError(404, tr("{key} steht nicht im Katalog.", key=repr(key)))
    versions = {k: v["version"] for k, v in installed.items()}
    best = catalog.best_version(pkg, core_version(), versions, _channel(key, installed)[0])
    if best is None:
        raise HttpError(409, tr("Keine Fassung von {key} passt zu diesem Server und seinem Kanal.", key=repr(key)))
    kind = "update" if key in installed else "install"
    if kind == "update" and installed[key]["version"] == best["version"]:
        raise HttpError(409, tr("{key} {version} ist schon installiert.", key=key, version=best['version']))
    try:
        return install_from(source, pkg, best, kind, key)
    except catalog.CatalogError as exc:
        raise HttpError(502, str(exc)) from exc


@router.post("/builtin/{name}/setup")
def setup_builtin(request, name: str):
    """Ein deinstalliertes Modul der WebSuite wieder einrichten - der Code liegt im Baum (Core 1.3.9)."""
    from core.backend.platform.modules_api import enqueue_builtin

    require_admin(request, tr("Installieren darf nur ein Administrator."))
    require_recent_login(request)
    return enqueue_builtin(name)


# --- Quellen -------------------------------------------------------------------------------------


@router.get("/sources")
def list_sources(request):
    require_admin(request, tr("Quellen sieht nur ein Administrator."))
    return {"sources": [s.public() for s in sources.all_sources()]}


@router.post("/sources")
def add_source(request, body: dict = Body(...)):
    """Eine Quelle hinterlegen - sie wird einmal geladen, sonst nicht gespeichert."""
    require_admin(request, tr("Quellen hinterlegt nur ein Administrator."))
    require_recent_login(request)
    try:
        return sources.add(body).public()
    except catalog.CatalogError as exc:
        raise HttpError(400, str(exc)) from exc


@router.put("/sources/{source_id}")
def change_source(request, source_id: str, body: dict = Body(...)):
    require_admin(request, tr("Quellen ändert nur ein Administrator."))
    require_recent_login(request)
    try:
        return sources.change(source_id, body).public()
    except LookupError as exc:
        raise HttpError(404, tr("Diese Quelle gibt es nicht.")) from exc
    except catalog.CatalogError as exc:
        raise HttpError(400, str(exc)) from exc


@router.delete("/sources/{source_id}")
def remove_source(request, source_id: str):
    """Die Quelle entfernen - Module daraus bleiben installiert, Updates kommen keine mehr."""
    require_admin(request, tr("Quellen ändert nur ein Administrator."))
    require_recent_login(request)
    try:
        sources.remove(source_id)
    except LookupError as exc:
        raise HttpError(404, tr("Diese Quelle gibt es nicht.")) from exc
    return {"ok": True}
