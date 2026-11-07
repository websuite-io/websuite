"""
Die Einstellungen der Gespraeche: Arten, Ablage, Groessengrenze - lesen mit Voreinstellung, pruefen
beim Speichern.

**Arten.** Je Art ein Schluessel (bleibt, auch wenn der Name sich aendert; gespeicherte Gespraeche
tragen ihn), ein Name, an/aus, ein Farbton (1-5, die Farben `chart-*` des Designs) und wahlweise ein
Status, den das Speichern **vorschlaegt** (nach dem Closing „Kunde“) - gesetzt wird er nur, wenn der
Mensch es beim Speichern bestaetigt.

**Grenze.** `max_mb` je Datei, hoechstens `HARD_MAX_MB`: jede Datei geht ueber den Server, auch
wenn sie in Nextcloud landet, und liegt dabei kurz im Zwischenspeicher.
"""

from __future__ import annotations

import re

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from modules.crm.public import ORGANIZATION_STATUSES

from .models import ConversationSettings

DEFAULT_KINDS = [
    {"key": "opening", "label": "Opening", "enabled": True, "tone": 2, "suggest_status": ""},
    {"key": "setting", "label": "Setting", "enabled": True, "tone": 4, "suggest_status": ""},
    {"key": "closing", "label": "Closing", "enabled": True, "tone": 3, "suggest_status": "kunde"},
    {"key": "kundenmeeting", "label": "Kundenmeeting", "enabled": True, "tone": 5, "suggest_status": ""},
]
STORAGES = ("nextcloud", "local")
DEFAULT_MAX_MB = 500
HARD_MAX_MB = 2048
MAX_KINDS = 30
KEY = re.compile(r"^[a-z0-9_]{1,40}$")


def kinds() -> list[dict]:
    """Alle Arten in ihrer Reihenfolge - auch die ausgeschalteten (gespeicherte Gespraeche tragen sie)."""
    stored = ConversationSettings.objects.filter(pk=1).values_list("kinds", flat=True).first()
    return [dict(k) for k in (stored or DEFAULT_KINDS)]


def kind(key: str) -> dict | None:
    return next((k for k in kinds() if k["key"] == key), None)


def current() -> dict:
    row = ConversationSettings.objects.filter(pk=1).first()
    return {
        "kinds": kinds(),
        "storage": row.storage if row else "nextcloud",
        "max_mb": row.max_mb if row else DEFAULT_MAX_MB,
    }


def max_bytes() -> int:
    return current()["max_mb"] * 1024 * 1024


def slug(label: str) -> str:
    text = label.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:40] or "art"


def clean_kinds(value) -> list[dict]:
    """Die Arten aus der Anfrage - Schluessel bleiben, neue bekommen einen aus dem Namen."""
    if not isinstance(value, list) or not value:
        raise DataRuleError(tr("Mindestens eine Art."))
    if len(value) > MAX_KINDS:
        raise DataRuleError(tr("Höchstens {max} Arten.", max=MAX_KINDS))
    statuses = dict(ORGANIZATION_STATUSES)
    out, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise DataRuleError(tr("Eine Art ist kein Objekt."))
        label = str(item.get("label") or "").strip()[:80]
        if not label:
            raise DataRuleError(tr("Eine Art ohne Namen."))
        key = str(item.get("key") or "").strip() or slug(label)
        if not KEY.match(key):
            raise DataRuleError(tr("Ungültiger Schlüssel {key}.", key=repr(key)))
        base, n = key, 2
        while key in seen:
            key = f"{base[:37]}_{n}"
            n += 1
        seen.add(key)
        status = str(item.get("suggest_status") or "")
        if status and status not in statuses:
            raise DataRuleError(tr("Unbekannter Status {status}.", status=repr(status)))
        try:
            tone = min(5, max(1, int(item.get("tone") or 1)))
        except (TypeError, ValueError):
            tone = 1
        out.append({"key": key, "label": label, "enabled": item.get("enabled") is not False, "tone": tone,
                    "suggest_status": status})
    if not any(k["enabled"] for k in out):
        raise DataRuleError(tr("Mindestens eine Art muss an sein."))
    return out


def save(body: dict) -> dict:
    row = ConversationSettings.load()
    if "kinds" in body:
        row.kinds = clean_kinds(body["kinds"])
    elif not row.kinds:
        row.kinds = [dict(k) for k in DEFAULT_KINDS]
    if "storage" in body:
        if body["storage"] not in STORAGES:
            raise DataRuleError(tr("Unbekannte Ablage."))
        row.storage = body["storage"]
    if "max_mb" in body:
        try:
            value = int(body["max_mb"])
        except (TypeError, ValueError):
            raise DataRuleError(tr("Die Grenze ist keine Zahl.")) from None
        if not 1 <= value <= HARD_MAX_MB:
            raise DataRuleError(tr("Die Grenze liegt zwischen 1 und {max} MB.", max=HARD_MAX_MB))
        row.max_mb = value
    row.save()
    return current()
