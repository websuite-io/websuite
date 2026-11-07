"""
Wer welches Recht in einem Modul hat - `DATA_DIR/rights.json`.

Ein Modul meldet seine Rechte an (`register_right("erpnext.invoices", module="erpnext")`);
vergeben werden sie unter Einstellungen → Gruppen: je Gruppe und je Konto. Wirksam ist,
was das Konto selbst hat, plus alles aus seinen Gruppen. Administratoren (`is_staff`)
haben alle Rechte. Sieht ein Konto das Modul nicht (`registry/access.py`) oder ist es
abgeschaltet, gelten dessen Rechte nicht.

Eine Datei wie die Freigabe, nicht in der Datenbank: Gruppen aus Libre Workspace lassen
sich so schon vergeben, bevor sich ihr erstes Mitglied angemeldet hat. Konten stehen mit
ihrem Benutzernamen darin.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from core.backend.i18n import tr

RIGHTS_FILE = "rights.json"

_cache: dict[str, tuple[float, dict]] = {}


def rights_path(data_dir: Path) -> Path:
    return Path(data_dir) / RIGHTS_FILE


def _clean(mapping) -> dict[str, tuple[str, ...]]:
    if not isinstance(mapping, dict):
        return {}
    result = {}
    for key, names in mapping.items():
        if isinstance(names, (list, tuple)):
            cleaned = tuple(sorted({str(n) for n in names if str(n).strip()}))
            if cleaned:
                result[str(key)] = cleaned
    return result


def read_rights(data_dir: Path) -> dict:
    """`{"groups": {gruppe: (recht, …)}, "users": {benutzer: (recht, …)}}` - leer ohne Datei."""
    path = rights_path(data_dir)
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {"groups": {}, "users": {}}
    cached = _cache.get(str(path))
    if cached and cached[0] == stamp:
        return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # Kaputte Datei: niemand bekommt ein Recht dazu - Administratoren haben ohnehin alle.
        data = {}
    result = {"groups": _clean(data.get("groups")), "users": _clean(data.get("users"))}
    _cache[str(path)] = (stamp, result)
    return result


def write_rights(data_dir: Path, rights: dict) -> None:
    path = rights_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {kind: {k: sorted(v) for k, v in sorted(_clean(rights.get(kind, {})).items())}
               for kind in ("groups", "users")}
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    _cache.pop(str(path), None)


def with_entry(rights: dict, kind: str, key: str, names) -> dict:
    """Die Rechte einer Gruppe oder eines Kontos ersetzen - nur angemeldete."""
    from core.backend.registry import RIGHTS

    known = tuple(sorted({str(n) for n in names if str(n) in RIGHTS}))
    result = {k: dict(v) for k, v in rights.items()}
    result.setdefault(kind, {})
    result[kind].pop(key, None)
    if known:
        result[kind][key] = known
    return result


def without_group(rights: dict, group: str) -> dict:
    result = {k: dict(v) for k, v in rights.items()}
    result.get("groups", {}).pop(group, None)
    return result


def rights_of(user) -> set[str]:
    """Alle Rechte, die dieses Konto gerade hat."""
    from django.conf import settings

    from core.backend.registry import RIGHTS
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    if not getattr(user, "is_authenticated", False):
        return set()
    if getattr(user, "is_staff", False):
        wanted = set(RIGHTS)
    else:
        stored = read_rights(settings.DATA_DIR)
        wanted = set(stored["users"].get(user.get_username(), ()))
        for group in user.groups.values_list("name", flat=True):
            wanted |= set(stored["groups"].get(group, ()))
    return {name for name in wanted
            if name in RIGHTS and is_enabled(RIGHTS[name].module) and is_allowed(user, RIGHTS[name].module)}


def has_right(user, name: str) -> bool:
    return name in rights_of(user)


def require_right(user, name: str) -> None:
    from ninja.errors import HttpError

    if not has_right(user, name):
        raise HttpError(403, tr("Dafür fehlt dir das Recht - ein Administrator vergibt es unter Einstellungen → Organisation → Gruppen und Rechte."))
