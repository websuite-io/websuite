"""
Die Lizenz bestaetigen - `DATA_DIR/license.json`, einmal je Installation.

Die Einrichtung (`/einrichtung`) zeigt dem ersten Administrator die
Kurzfassung der Lizenz; erst nach seiner Zustimmung laesst die Huelle die App
benutzen. Festgehalten wird, wer wann welche Fassung bestaetigt hat.

**Was die Bestaetigung ist und was nicht:** Die AGPL muss niemand annehmen, um
die Software auszufuehren (Abschnitt 9), und sie erlaubt keine Gebuehren auf
den Code (Abschnitt 10). Die Zustimmung haelt fest, dass die Bedingungen -
vor allem die zur Marke WebSuite (licenses/ADDITIONAL-TERMS.md 7(e) und
licenses/TRADEMARKS.md) - gelesen sind.

Eine eigene Datei, wie `module_access.json`: sie gehoert weder dem Installer
noch einem Konto, sondern der Installation. Die Sperre selbst steht vorne in
`core/frontend/shell/Shell.svelte`; Schluessel und MCP setzen eine
eingerichtete Installation voraus und werden hier nicht gesperrt.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.registry.activation import REPO_ROOT
from core.backend.i18n import tr

#: Die Fassung von Kurzfassung, Zusaetzen und Markenrichtlinie (`licenses/`). Aendert sich
#: daran etwas am Sinn, wird sie erhoeht - dann fragt die Einrichtung neu.
LICENSE_VERSION = "2026-10-18.2"

LICENSE_FILE = "license.json"

#: Die Volltexte des Core - die Dateien im Repository, keine Kopie. `LICENSE` und
#: `COPYRIGHT.md` liegen an der Wurzel (dort suchen Forgejo und Lizenz-Scanner).
CORE_TEXTS = {
    "agpl": "LICENSE",
    "copyright": "COPYRIGHT.md",
}


def texts() -> dict[str, str]:
    """
    Was `/api/license/text/<name>` ausliefert: die Texte des Core und die, die das Produkt unter
    `legal` nennt (`terms`, `trademarks`, `commercial` - bei WebSuite in `licenses/`). Was hier
    nicht steht, liefert die API nicht aus.
    """
    from core.backend.registry.activation import LEGAL_TEXTS

    legal = getattr(settings.PRODUCT, "legal", {}) or {}
    return {**CORE_TEXTS, **{key: legal[key] for key in LEGAL_TEXTS if key in legal}}

_cache: dict[str, tuple[float, dict]] = {}


def license_path(data_dir: Path) -> Path:
    return Path(data_dir) / LICENSE_FILE


def read_license(data_dir: Path) -> dict:
    """Was in `license.json` steht - leer, wenn es sie nicht gibt oder sie kaputt ist."""
    path = license_path(data_dir)
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {}
    cached = _cache.get(str(path))
    if cached and cached[0] == stamp:
        return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # Kaputt heisst: noch einmal bestaetigen - nicht: den Server sperren.
        data = {}
    result = data if isinstance(data, dict) else {}
    _cache[str(path)] = (stamp, result)
    return result


def write_license(data_dir: Path, record: dict) -> None:
    """Atomar schreiben, wie `write_access`."""
    path = license_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    _cache.pop(str(path), None)


def license_status(data_dir: Path) -> dict:
    record = read_license(data_dir)
    return {
        "version": LICENSE_VERSION,
        # Eine aeltere Fassung gilt nicht - die neue hat noch niemand gelesen.
        "accepted": record.get("version") == LICENSE_VERSION,
        "accepted_by": record.get("accepted_by"),
        "accepted_at": record.get("accepted_at"),
        "accepted_version": record.get("version"),
    }


router = Router(auth=django_auth)


@router.get("")
def status(request):
    # Der Kanal (`MODULSTACK_CHANNEL`): in einer Vorabversion warnt die Kurzfassung davor.
    return {**license_status(settings.DATA_DIR), "channel": settings.CHANNEL}


@router.get("/text/{name}")
def text(request, name: str):
    """Ein Volltext als reiner Text, fuer den Dialog „Ganze Lizenz lesen"."""
    known = texts()
    if name not in known:
        raise HttpError(404, tr("Diesen Text gibt es nicht."))
    body = (REPO_ROOT / known[name]).read_text(encoding="utf-8")
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


@router.post("/accept")
def accept(request):
    """Nur ein Administrator stimmt fuer die Installation zu."""
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Lizenz bestätigt ein Administrator."))
    write_license(
        settings.DATA_DIR,
        {
            "version": LICENSE_VERSION,
            "accepted_by": request.user.get_username(),
            "accepted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
    )
    return license_status(settings.DATA_DIR)
