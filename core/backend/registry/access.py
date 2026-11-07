"""
Welche Gruppen ein Modul sehen duerfen - `DATA_DIR/module_access.json`.

Ohne Eintrag gilt, was das Modul in `module.json` sagt (`access`): `all` fuer alle,
`admin` nur fuer Administratoren (etwa der Server). Mit Eintrag nur fuer Konten in
einer der genannten Gruppen - und immer fuer Administratoren (`is_staff`), sonst
koennte sich niemand mehr selbst die Freigabe zurueckgeben. Zwei Merker statt
Gruppen: `*` heisst alle, `@admin` nur Administratoren - damit laesst sich die
Vorgabe des Moduls in beide Richtungen ueberschreiben.

Eine eigene Datei und nicht `modules.json`: die gehoert dem Installer, der sie
samt `.prev` fuer den Rueckweg nach einem gescheiterten Neustart verwaltet.
Eine Freigabe ist keine Installation und soll dabei nicht mitrollen.

Die Gruppen sind die Gruppen von Django: bei Anmeldung ueber Libre Workspace
(OIDC) bei jeder Anmeldung aus dem Anspruch `groups` gesetzt, bei lokalen
Konten unter Einstellungen → Gruppen. Genannt werden sie beim Namen, auch wenn
es die Gruppe noch nicht gibt (eine Gruppe aus OIDC entsteht erst mit der
ersten Anmeldung eines Mitglieds).

Durchgesetzt wird es in `platform/module_gate.py` (403) und in MCP; die
Oberflaeche blendet aus, was nicht freigegeben ist (`allowed` in
`/api/modules`).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from core.backend.i18n import tr

ACCESS_FILE = "module_access.json"
#: Merker in der Freigabe: alle Angemeldeten bzw. nur Administratoren.
EVERYONE = "*"
ADMINS = "@admin"

_cache: dict[str, tuple[float, dict[str, tuple[str, ...]]]] = {}


class AccessError(RuntimeError):
    """Die Datei ist kaputt - die Meldung sagt, wo."""


def access_path(data_dir: Path) -> Path:
    return Path(data_dir) / ACCESS_FILE


def read_access(data_dir: Path) -> dict[str, tuple[str, ...]]:
    """`{modul: (gruppe, …)}` - leer, wenn es die Datei nicht gibt."""
    path = access_path(data_dir)
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {}
    cached = _cache.get(str(path))
    if cached and cached[0] == stamp:
        return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AccessError(tr("{path} ist kein gueltiges JSON: {exc}", path=path, exc=exc)) from exc
    groups = data.get("groups", {}) if isinstance(data, dict) else {}
    if not isinstance(groups, dict):
        raise AccessError(tr("{path}: 'groups' muss ein Objekt sein.", path=path))
    result = {
        str(module): tuple(sorted({str(g) for g in names if str(g).strip()}))
        for module, names in groups.items()
        if isinstance(names, list)
    }
    result = {m: g for m, g in result.items() if g}
    _cache[str(path)] = (stamp, result)
    return result


def write_access(data_dir: Path, access: dict[str, tuple[str, ...]]) -> None:
    """Atomar schreiben; Module ohne Gruppen fallen heraus (= fuer alle)."""
    path = access_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    payload = {"groups": {m: sorted(g) for m, g in sorted(access.items()) if g}}
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    _cache.pop(str(path), None)


def with_groups(access: dict[str, tuple[str, ...]], module: str, groups) -> dict[str, tuple[str, ...]]:
    cleaned = tuple(sorted({str(g).strip() for g in groups if str(g).strip()}))
    # Ein Merker steht allein: „alle“ oder „nur Administratoren“ neben Gruppen ergibt keinen Sinn.
    for marker in (EVERYONE, ADMINS):
        if marker in cleaned:
            cleaned = (marker,)
    result = {m: g for m, g in access.items() if m != module}
    if cleaned:
        result[module] = cleaned
    return result


def groups_for(module: str) -> tuple[str, ...]:
    """Die Gruppen eines Moduls; eine Erweiterung folgt ihrem Modul."""
    from django.conf import settings

    try:
        access = read_access(settings.DATA_DIR)
    except AccessError:
        # Kaputte Datei: lieber niemanden aussperren als alle - die Module
        # bleiben ohnehin hinter der Anmeldung.
        return ()
    return access.get(module) or access.get(module.split(".", 1)[0], ())


def default_access(module: str) -> str:
    """`all` oder `admin` aus `module.json` - eine Erweiterung folgt ihrem Modul."""
    from django.conf import settings

    root = module.split(".", 1)[0]
    for spec in getattr(settings.PRODUCT, "modules", ()):
        if spec.name == root:
            return getattr(spec, "access", "all")
    return "all"


def user_groups(user) -> set[str]:
    if not getattr(user, "is_authenticated", False):
        return set()
    return set(user.groups.values_list("name", flat=True))


def is_allowed(user, module: str) -> bool:
    """Darf dieses Konto das Modul sehen? Core und Administratoren immer."""
    if module == "core":
        return True
    wanted = groups_for(module) or ((ADMINS,) if default_access(module) == "admin" else ())
    if not wanted or EVERYONE in wanted:
        return True
    if getattr(user, "is_staff", False):
        return True
    return bool(user_groups(user) & set(wanted))
