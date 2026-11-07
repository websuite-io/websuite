"""
Die Fenster eines Kontos (Desktop 0.4): welche offen sind, wo sie liegen, wo sie angedockt sind -
und ob die Tastenkuerzel gelten.

Gespeichert in den Einstellungen des Moduls am Konto (`ModuleSettings` des Core, Zeile `desktop`):
`{"windows": [...], "snapped": {...}, "shortcuts": true}`. Nach dem Neuladen, nach einem Neustart
des Browsers und auf einem zweiten Geraet sind die Fenster wieder da.

Was hier steht, wird spaeter zur `src` eines Rahmens - deshalb wird es geprueft, nicht nur
gespeichert: eine Seite der App (`params.href`) nur als Pfad der App, eine fremde Seite
(`params.url`) nur als `https://`/`http://`. Jedes Konto liest und schreibt nur seine eigene Zeile;
eine Kennung eines anderen Kontos gibt es in der Anfrage gar nicht.
"""

import json
import math

from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.platform.models import ModuleSettings
from core.backend.platform.app_paths import is_app_path

router = Router(auth=django_auth)

MODULE = "desktop"

#: So viele Fenster merkt sich ein Konto - mehr stehen auf keinem Schirm.
MAX_WINDOWS = 30
#: Groesse des ganzen Zustands in Zeichen (JSON).
MAX_SIZE = 64_000
STATES = ("normal", "minimized", "maximized")
#: Die Layouts aus `frontend/lib/snap.ts`.
LAYOUTS = ("halves", "twoThirdsLeft", "twoThirdsRight", "thirds", "quadrants")


def _row(user) -> ModuleSettings | None:
    return ModuleSettings.objects.filter(user=user, module=MODULE).first()


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _rect(value) -> dict | None:
    if not isinstance(value, dict) or not all(_number(value.get(k)) for k in ("x", "y", "width", "height")):
        return None
    return {k: value[k] for k in ("x", "y", "width", "height")}


def _text(value, limit: int) -> bool:
    return isinstance(value, str) and 0 < len(value) <= limit


def app_path(value) -> bool:
    """Ein Pfad der App - nie `//andere.seite`, `/\\andere.seite`, Steuerzeichen oder eine volle Adresse."""
    return is_app_path(value, 2000)


def web_url(value) -> bool:
    return isinstance(value, str) and value.lower().startswith(("https://", "http://")) and len(value) <= 2000


def _params(value) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict) or len(value) > 10:
        raise HttpError(422, tr("Die Angaben eines Fensters sind ungueltig."))
    for key, item in value.items():
        if not _text(key, 40) or not (isinstance(item, (str, bool)) or _number(item)):
            raise HttpError(422, tr("Die Angaben eines Fensters sind ungueltig."))
        if isinstance(item, str) and len(item) > 2000:
            raise HttpError(422, tr("Die Angaben eines Fensters sind ungueltig."))
    if "href" in value and not app_path(value["href"]):
        raise HttpError(422, tr("Eine Seite im Fenster muss eine Seite der App sein."))
    if "url" in value and not web_url(value["url"]):
        raise HttpError(422, tr("Eine fremde Seite im Fenster braucht eine Adresse mit https:// oder http://."))
    return dict(value)


def clean_windows(raw) -> list[dict]:
    if not isinstance(raw, list):
        raise HttpError(422, tr("'windows' muss eine Liste sein."))
    if len(raw) > MAX_WINDOWS:
        raise HttpError(422, tr("Hoechstens {count} Fenster.", count=MAX_WINDOWS))
    out, seen = [], set()
    for item in raw:
        rect = _rect(item)
        if rect is None or not _text(item.get("id"), 300) or not _text(item.get("kind"), 64):
            raise HttpError(422, tr("Ein Fenster ist unvollstaendig."))
        if not isinstance(item.get("title"), str) or len(item["title"]) > 200:
            raise HttpError(422, tr("Ein Fenster ist unvollstaendig."))
        if item.get("state") not in STATES or not _number(item.get("z")):
            raise HttpError(422, tr("Ein Fenster ist unvollstaendig."))
        if item["id"] in seen:
            raise HttpError(422, tr("Ein Fenster steht doppelt in der Liste."))
        seen.add(item["id"])
        icon = item.get("icon")
        window = {
            "id": item["id"],
            "kind": item["kind"],
            "title": item["title"],
            "params": _params(item.get("params")),
            "state": item["state"],
            "z": item["z"],
            **rect,
            "restore": _rect(item.get("restore")),
        }
        if _text(icon, 64):
            window["icon"] = icon
        out.append(window)
    return out


def clean_snapped(raw, ids: set[str]) -> dict:
    if not isinstance(raw, dict):
        raise HttpError(422, tr("'snapped' muss ein Objekt sein."))
    out = {}
    for key, item in raw.items():
        # Was zu keinem offenen Fenster gehoert, faellt still weg.
        if key not in ids or not isinstance(item, dict):
            continue
        zone, restore = item.get("zone"), _rect(item.get("restore"))
        if not isinstance(zone, dict) or zone.get("layout") not in LAYOUTS or restore is None:
            continue
        index = zone.get("zone")
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < 4:
            continue
        out[key] = {"zone": {"layout": zone["layout"], "zone": index}, "restore": restore}
    return out


def serialize(row: ModuleSettings | None) -> dict:
    values = (row.values if row else None) or {}
    windows = values.get("windows")
    return {
        # `null`: noch nie gespeichert - die Seite faengt ohne Fenster an.
        "windows": windows if isinstance(windows, list) else None,
        "snapped": values.get("snapped") if isinstance(values.get("snapped"), dict) else {},
        "shortcuts": values.get("shortcuts") is not False,
        "saved_at": values.get("saved_at"),
    }


@router.get("")
def read_windows(request):
    return serialize(_row(request.user))


@router.put("")
def save_windows(request, body: dict = Body(...)):
    """
    `{"windows": [...], "snapped": {...}, "shortcuts": bool}` - jedes Feld darf fehlen, dann bleibt
    es, wie es ist. Andere Schluessel der Zeile bleiben unberuehrt.
    """
    if not isinstance(body, dict):
        raise HttpError(422, tr("Der Zustand der Fenster ist ungueltig."))
    if len(json.dumps(body, default=str)) > MAX_SIZE:
        raise HttpError(413, tr("Der Zustand der Fenster ist zu gross."))
    row = _row(request.user)
    values = dict((row.values if row else None) or {})

    if "windows" in body:
        values["windows"] = clean_windows(body["windows"])
        values["saved_at"] = timezone.now().isoformat()
    ids = {w["id"] for w in values.get("windows") or []}
    if "snapped" in body:
        values["snapped"] = clean_snapped(body["snapped"], ids)
    elif "windows" in body:
        values["snapped"] = clean_snapped(values.get("snapped") or {}, ids)
    if "shortcuts" in body:
        if not isinstance(body["shortcuts"], bool):
            raise HttpError(422, tr("'shortcuts' muss wahr oder falsch sein."))
        values["shortcuts"] = body["shortcuts"]

    if row is None:
        row = ModuleSettings.objects.create(user=request.user, module=MODULE, values=values)
    else:
        row.values = values
        row.save(update_fields=["values", "updated_at"])
    return serialize(row)
