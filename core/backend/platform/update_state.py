"""
Der Stand der Updates, den mehrere Teile lesen - `DATA_DIR/update.json` (Kanal, automatisch, Kanal
je Modul, `hold`) und die installierte Version.

Im Core, weil der Store (Kanal je Modul) und Einstellungen → Über (Version) ihn brauchen, auch
wenn die Erweiterung `core.updates` (Updates aus der App, `core/extensions/updates/`) aus ist.
`modulstack-update` (root) liest `update.json` - Form und Ort aendern sich hier nicht.
"""

import functools
import json
import subprocess
from pathlib import Path

from django.conf import settings

from core.backend.platform import channels
from core.backend.i18n import tr


def read_update_json() -> dict:
    try:
        data = json.loads((Path(settings.DATA_DIR) / "update.json").read_text())
    except (OSError, ValueError):
        data = {}
    return data if isinstance(data, dict) else {}


def write_update_json(data: dict) -> None:
    path = Path(settings.DATA_DIR) / "update.json"
    tmp = path.with_suffix(".neu")
    tmp.write_text(json.dumps(data))
    tmp.replace(path)


def module_channels() -> dict[str, str]:
    """
    Module, die einem anderen Kanal folgen als der Server (`update.json` → `modules`) - etwa
    `{"crm": "beta"}` (Einzel-Updates, Core 1.3.2). root liest davon nichts: es gilt nur im Store.
    """
    raw = read_update_json().get("modules")
    if not isinstance(raw, dict):
        return {}
    # Fuer Module ist der Kanal ihre Stufe (`beta`, `release`) - nicht die Edition.
    return {str(k): channels.stage_for(v) for k, v in raw.items() if channels.stage_for(v)}


def channel_for(module: str) -> str:
    """Der Kanal eines Moduls: seine Abweichung, sonst der des Servers."""
    return module_channels().get(module) or channels.stage_for(preferences()["channel"])


def set_module_channel(module: str, channel: str | None) -> None:
    """Abweichung setzen - `None` heisst: wieder dem Server folgen."""
    if channel is not None:
        channel = channels.stage_for(channel)
        if channel is None:
            raise ValueError(tr("Unbekannter Kanal."))
    data = read_update_json()
    found = module_channels()
    if channel is None:
        found.pop(module, None)
    else:
        found[module] = channel
    data["modules"] = found
    write_update_json(data)


def preferences() -> dict:
    """Kanal und „automatisch“ - aus `update.json`, sonst aus der Installation."""
    data = read_update_json()
    # Der Wunsch der App, sonst der Kanal des letzten Updates, sonst der alte Kanal der Installation.
    channel = (channels.channel_name(data.get("channel"))
               or channels.channel_name(getattr(settings, "UPDATE_CHANNEL", ""))
               or channels.channel_name(settings.CHANNEL) or "community")
    auto = data.get("auto")
    if not isinstance(auto, bool):
        auto = channel != "community"
    return {"channel": channel, "auto": auto, "policy": policy(data)}


#: Woher nachts ein Update kommt: `direct` (gleich hier) oder `test` (erst, wenn der Testserver es hatte).
WAYS = ("direct", "test")


def policy(data: dict | None = None) -> dict[str, str]:
    """Sicherheits- und Funktionsupdates je `direct` oder `test` (`update.json` → `policy`), Vorgabe direkt."""
    raw = (read_update_json() if data is None else data).get("policy")
    raw = raw if isinstance(raw, dict) else {}
    return {kind: raw.get(kind) if raw.get(kind) in WAYS else "direct" for kind in ("security", "features")}


def allowed_channels() -> list[str]:
    """
    Welche Kanaele die App anbietet (`docs/roadmap/v1-3/editionen.md`): Business und Community immer, **Beta**
    nur mit Business-Schluessel (der Testserver, auf Wunsch auch der Produktivserver - die Oberflaeche fragt dort
    nach), **Alpha** (rein intern) nur einem Server, der schon darin laeuft - bei der Installation gewaehlt
    (`--channel alpha`). Der laufende Kanal bleibt immer waehlbar.
    """
    from core.backend.platform.edition import edition_status

    current = preferences()["channel"]
    status = edition_status(Path(settings.DATA_DIR))
    business = status["edition"] == "business"
    return [c for c in channels.CHANNELS
            if c in ("business", "community") or c == current or (c == "beta" and business)]


def leave_test_channel(edition: str) -> None:
    """
    Nach dem Entfernen des Schluessels: hatte die App Beta gewaehlt, gilt wieder Community (mit Schluessel
    Business). Alpha (intern, nicht ueber den Schluessel) bleibt.
    """
    data = read_update_json()
    if channels.channel_name(data.get("channel")) == "beta":
        write_update_json({**data, "channel": "business" if edition == "business" else "community"})


def _git(*args: str, timeout: int = 15) -> str:
    result = subprocess.run(
        ["git", "-C", str(settings.REPO_ROOT), *args],
        capture_output=True, text=True, timeout=timeout, check=True,
    )
    return result.stdout


def running_version() -> str | None:
    try:
        return _git("describe", "--tags", "--abbrev=0", "--match", "v[0-9]*").strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


@functools.cache
def installed_release() -> str | None:
    """
    Die installierte Version mit Stufe, zum Anzeigen: `1.3.0-beta.18`.

    `core/core.json` traegt nur `1.3.0` - daran pruefen die Module `requires_core`, das bleibt so.
    Die Stufe steht im Tag. Liegt der Stand nach dem Tag (Entwicklung), haengt `git describe`
    an, wie weit: `1.3.0-beta.18-3-g09e6dd3`. Gilt bis zum Neustart - ein Update startet neu.
    """
    try:
        found = _git("describe", "--tags", "--match", "v[0-9]*").strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return found.removeprefix("v") or None
