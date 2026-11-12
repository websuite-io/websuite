"""
Updates in der App - Einstellungen → Updates (`docs/roadmap/v1-3/kanaele.md`). Eine Erweiterung des
Core (`core.updates`); der gemeinsame Stand (`update.json`, Kanal je Modul, Version) liegt im Core
(`platform/update_state.py`).

Die App aktualisiert nicht selbst: sie darf kein `sudo`. Sie schreibt, was der Administrator
will, nach `DATA_DIR/update.json` (Kanal, automatisch) und einen Auftrag nach
`DATA_DIR/update-request`; die Unit `modulstack-update-request.path` startet daraufhin
`modulstack-update` als root. Dessen Stand liest die App aus `STATE_DIR/status.json`
(root-eigen, fuer die Gruppe des Dienstes lesbar).

Kanal waehlen und aktualisieren installieren Code - also nur Administratoren, frisch angemeldet
und nicht mit Schluessel (`SESSION_ONLY`).
"""

import json
import os
import subprocess
import time
from pathlib import Path

from django.conf import settings
from ninja import Body, Router, Schema
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.platform import channels
from core.backend.platform.update_state import (
    _git,
    WAYS,
    allowed_channels,
    policy,
    preferences,
    read_update_json,
    running_version,
    write_update_json,
)
from core.backend.i18n import tr

router = Router(auth=django_auth)

#: Wo `modulstack-update` seinen Stand ablegt; fehlt der Ordner, ist dieser Server nicht dafuer
#: eingerichtet (Entwicklung, aeltere Installation).
STATE_DIR = Path(os.environ.get("MODULSTACK_UPDATE_STATE") or "/var/lib/modulstack-update")
#: Wie lange die Liste der Versionen aus dem Repository gilt.
CACHE_SECONDS = 600

_remote: dict = {"at": 0.0, "tags": None}


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Updates verwaltet nur ein Administrator."))


def blocking_modules(latest: str | None) -> list[dict]:
    """
    Installierte Module, die die neueste Core-Version nicht zulassen (`requires_core`) - solange es
    welche gibt, wartet das naechtliche Core-Update (Einzel-Updates, Stufe 5). Ein Update der Module
    behebt das meist; dann laeuft der Core in der naechsten Nacht.
    """
    from core.backend.registry.activation import ActivationError, satisfies

    if not latest:
        return []
    version = latest.removeprefix("v")
    out = []
    for spec in settings.PRODUCT.modules:
        try:
            ok = satisfies(version, spec.requires_core)
        except ActivationError:
            continue
        if not ok:
            out.append({"name": spec.name, "label": spec.label or spec.name, "requires_core": spec.requires_core})
    return out


def refresh_hold(latest: str | None, running: str | None) -> list[dict]:
    """`hold` in `update.json` setzen: root liest es und laesst das naechtliche Core-Update warten."""
    blocked = blocking_modules(latest) if channels.newer(latest, running) else []
    data = read_update_json()
    if bool(data.get("hold")) != bool(blocked):
        write_update_json({**data, "hold": bool(blocked)})
    return blocked


def hold_interval() -> int:
    """Stuendlich - nur auf einem Server, der Updates aus der App bekommt."""
    return 60 if STATE_DIR.is_dir() else 0


def check_hold() -> str:
    prefs = preferences()
    tags = remote_tags(refresh=True)
    if tags is None:
        return "Repository nicht erreichbar"
    blocked = refresh_hold(channels.latest(tags, prefs["channel"]), running_version())
    return f"wartet auf {', '.join(b['label'] for b in blocked)}" if blocked else ""


def remote_tags(refresh: bool = False) -> list[str] | None:
    """Die Versionen im Repository - `None`, wenn es nicht erreichbar ist."""
    if refresh or _remote["tags"] is None or time.monotonic() - _remote["at"] > CACHE_SECONDS:
        try:
            _remote["tags"] = _git("ls-remote", "--tags", "--refs", "origin").splitlines()
        except (OSError, subprocess.SubprocessError):
            _remote["tags"] = None
        _remote["at"] = time.monotonic()
    return _remote["tags"]


def server_status() -> dict | None:
    try:
        data = json.loads((STATE_DIR / "status.json").read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


@router.get("")
def overview(request, refresh: bool = False):
    require_admin(request)
    prefs = preferences()
    running = running_version()
    tags = remote_tags(refresh)
    latest = channels.latest(tags, prefs["channel"]) if tags is not None else None
    blocked = refresh_hold(latest, running)
    return {
        **prefs,
        "running": running,
        "latest": latest,
        "reachable": tags is not None,
        "newer": channels.newer(latest, running),
        # Der Kanal hat nur Aelteres: ein Wechsel nach unten wartet, bis er gleichzieht.
        "waiting": latest is not None and channels.newer(running, latest),
        "managed": STATE_DIR.is_dir(),
        # Im Container ist ein Update ein neues Image - die Seite sagt das statt `modulstack-update`.
        "container": bool(settings.CONTAINER),
        "requested": (Path(settings.DATA_DIR) / "update-request").exists(),
        "status": server_status(),
        # Module, die die neueste Version nicht zulassen - nachts wartet der Core auf sie.
        "blocked_by": blocked,
        # Beta nur mit Business-Schluessel, Alpha nur intern.
        "channels": allowed_channels(),
        # Was auf dem Testserver laeuft (vom Lizenzserver) - zum Uebernehmen, wenn es neuer ist.
        "test_server": _test_server(running),
        # Sicherheits-/Funktionsupdates „ueber den Testserver“ einstellbar (Business-Produktivserver).
        "policy_allowed": _test_server(running, any_version=True) is not None,
    }


class PreferencesIn(Schema):
    channel: str
    auto: bool
    #: `{"security": "direct"|"test", "features": "direct"|"test"}` - nur ein Business-Produktivserver
    policy: dict | None = None


@router.put("")
def save_preferences(request, body: PreferencesIn):
    require_admin(request)
    require_recent_login(request)
    channel = channels.channel_name(body.channel)
    if channel is None:
        raise HttpError(400, tr("Unbekannter Kanal."))
    if channel not in allowed_channels():
        raise HttpError(403, tr("Den Kanal Beta gibt es nur mit Business-Schlüssel, Alpha nur intern."))
    data = {**read_update_json(), "channel": channel, "auto": body.auto}
    if body.policy is not None:
        if set(body.policy) - {"security", "features"} or any(v not in WAYS for v in body.policy.values()):
            raise HttpError(400, tr("Unbekannte Einstellung."))
        wanted = {**policy(data), **body.policy}
        # „Ueber den Testserver“ gibt es nur auf dem Produktivserver mit Business-Schluessel.
        if "test" in wanted.values() and _test_server(running_version(), any_version=True) is None:
            raise HttpError(403, tr("Über den Testserver geht nur auf dem Produktivserver mit Business-Schlüssel."))
        data["policy"] = wanted
    # Die Kanaele der Module bleiben stehen.
    write_update_json(data)
    return overview(request)


def _test_server(running: str | None, any_version: bool = False) -> dict | None:
    """
    Der Testserver dieses Schluessels, wie ihn der Lizenzserver zuletzt nannte - nur auf dem Produktivserver einer
    gueltigen Business-Edition. `adoptable`: seine Version ist neuer als die laufende und keine Alpha.
    `any_version`: auch ohne bekannten Testserver (fuer die Einstellung „ueber den Testserver“).
    """
    from core.backend.platform.edition import edition_status, read_record

    status = edition_status(Path(settings.DATA_DIR))
    if status["edition"] != "business" or status["role"] != "production":
        return None
    found = read_record(Path(settings.DATA_DIR)).get("test_server")
    found = found if isinstance(found, dict) else {}
    version = f"v{found.get('version') or ''}"
    if channels.parse(version) is None:
        return {"version": None, "channel": None, "last_seen": None, "adoptable": False} if any_version else None
    return {"version": version, "channel": found.get("channel"), "last_seen": found.get("last_seen"),
            "adoptable": channels.stage_of(version) != "alpha" and channels.newer(version, running)}


@router.post("/adopt")
def adopt(request, body: dict = Body(...)):
    """
    Die Version des Testservers auf diesem Produktivserver einspielen: genau die, die der Lizenzserver fuer den
    Testserver nannte - der Auftrag geht wie „Jetzt aktualisieren“ an `modulstack-update` (`target`).
    """
    require_admin(request)
    require_recent_login(request)
    if settings.CONTAINER:
        raise HttpError(409, tr("Im Container kommen Updates mit einem neuen Image."))
    if not STATE_DIR.is_dir():
        raise HttpError(409, tr("Dieser Server ist für Updates aus der App nicht eingerichtet."))
    found = _test_server(running_version())
    if not found or not found["adoptable"] or body.get("version") != found["version"]:
        raise HttpError(409, tr("Diese Version läuft nicht auf dem Testserver oder ist nicht neuer."))
    write_update_json({**read_update_json(), "target": found["version"]})
    (Path(settings.DATA_DIR) / "update-request").touch()
    return {"requested": True}


@router.post("/run")
def run_update(request):
    require_admin(request)
    require_recent_login(request)
    if settings.CONTAINER:
        raise HttpError(409, tr("Im Container kommen Updates mit einem neuen Image."))
    if not STATE_DIR.is_dir():
        raise HttpError(409, tr("Dieser Server ist für Updates aus der App nicht eingerichtet."))
    # Ein normales Update: die neueste im Kanal - eine frueher gewuenschte Version gilt nicht mehr.
    data = read_update_json()
    if data.pop("target", None) is not None:
        write_update_json(data)
    (Path(settings.DATA_DIR) / "update-request").touch()
    return {"requested": True}
