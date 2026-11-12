"""
Aufbewahrungsfristen (Core 1.3.8, `docs/roadmap/v1-3-8/index.md#aufbewahrungsfristen`).

Module melden Tabellen mit Frist an (`register_retention`). Der Zeitplan `core.retention` loescht einmal am Tag,
was aelter ist - endgueltig, an Papierkorb und Verlauf vorbei, und schreibt je Tabelle ins Protokoll
(`core.retention.deleted` im Ereignisspeicher). Ein Administrator aendert die Frist unter Einstellungen → Daten →
Aufbewahrung; `0` heisst „nie loeschen“. Gemerkt in `DATA_DIR/retention.json` (`{"ki.conversations": 90}`).

    GET  /api/retention          die Fristen mit Vorgabe und Einstellung (Administrator)
    PUT  /api/retention/{name}   eine Frist aendern: `{"days": 90}` oder `0` (Administrator, frisch angemeldet)
"""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr

log = logging.getLogger(__name__)
FILE = "retention.json"
#: Hoechstens zehn Jahre - mehr ist „nie“.
MAX_DAYS = 3650

router = Router(auth=django_auth)


def _path() -> Path:
    return Path(settings.DATA_DIR) / FILE


def overrides() -> dict[str, int]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, int) and 0 <= v <= MAX_DAYS}


def days_for(entry) -> int:
    """Die Frist in Tagen - eingestellt oder die Vorgabe des Moduls; `0` heisst nie."""
    return overrides().get(entry.name, entry.days)


def cleanup() -> str:
    """Der Zeitplan `core.retention`: je Frist loeschen, was aelter ist, und es ins Protokoll schreiben."""
    from core.backend.registry import RETENTIONS
    from core.backend.registry.state import is_enabled

    from . import event_log

    done = []
    for entry in RETENTIONS.values():
        days = days_for(entry)
        if days <= 0 or not is_enabled(entry.module):
            continue
        before = timezone.now() - timedelta(days=days)
        rows = entry.model._base_manager.filter(**{f"{entry.field}__lt": before, **dict(entry.filter)})
        try:
            deleted, _ = rows.delete()
        except Exception:  # noqa: BLE001 - eine Tabelle darf die anderen nicht aufhalten
            log.exception("Frist %s: loeschen scheiterte", entry.name)
            continue
        if deleted:
            event_log.record("core.retention.deleted", source="core", subject_type="retention", subject_id=entry.name,
                             properties={"name": entry.name, "module": entry.module, "days": days, "deleted": deleted})
            done.append(f"{entry.name}: {deleted}")
    return ", ".join(done)


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Fristen ändert ein Administrator."))


def _list() -> list[dict]:
    from core.backend.registry import RETENTIONS
    from core.backend.registry.state import is_enabled

    stored = overrides()
    return [{"name": e.name, "module": e.module, "label": e.label, "default": e.days, "days": stored.get(e.name, e.days)}
            for e in sorted(RETENTIONS.values(), key=lambda e: e.name) if is_enabled(e.module)]


@router.get("")
def list_retention(request):
    _require_admin(request)
    return _list()


@router.put("/{name}")
def set_retention(request, name: str, body: dict = Body(...)):
    from core.backend.accounts.reauth import require_recent_login
    from core.backend.registry import RETENTIONS

    _require_admin(request)
    require_recent_login(request)
    days = body.get("days")
    if name not in RETENTIONS:
        raise HttpError(404, tr("Diese Frist gibt es nicht."))
    if isinstance(days, bool) or not isinstance(days, int) or not 0 <= days <= MAX_DAYS:
        raise HttpError(400, tr("Die Frist ist eine Zahl von Tagen zwischen 0 (nie) und {max}.", max=MAX_DAYS))
    stored = overrides()
    if days == RETENTIONS[name].days:
        stored.pop(name, None)
    else:
        stored[name] = days
    tmp = _path().with_suffix(".neu")
    tmp.write_text(json.dumps(stored, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(_path())
    return _list()
