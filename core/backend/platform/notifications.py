"""
Meldungen an Konten (Core 1.3.8) - die Glocke in der Kopfzeile, `/api/notifications`.

Ein Modul meldet etwas, das ein Konto wissen soll, ohne dass es gerade in der App ist („3 Abschnitte
sind fällig“):

    from core.backend.platform.notifications import notify
    notify(user, module="scripts", key="scripts.reminder.due", params={"count": 3},
           href="/scripts/practice", dedupe="due-2026-10-28")

- **Der Text ist ein Schluessel** fuer `t()` aus den Texten des Moduls, mit Werten - der Core kennt
  keinen Satz eines Moduls, und der Leser sieht ihn in seiner Sprache.
- **Nur, solange das Modul an ist** und das Konto es sehen darf - sonst entsteht keine Meldung, und
  vorhandene zeigt die Glocke nicht.
- **`dedupe`**: dieselbe Meldung nur einmal (je Konto, Modul und Schluessel) - etwa einmal am Tag.
- **Nur eigene:** jedes Konto liest und quittiert nur seine. Nur mit Sitzung (`SESSION_ONLY`).
- **Aufgeraeumt:** je Konto bleiben die neuesten `KEEP` Meldungen.
"""

import uuid

from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr

from .models import Notification
from core.backend.platform.app_paths import is_app_path

router = Router(auth=django_auth)

#: So viele Meldungen behaelt ein Konto - aeltere fallen beim naechsten Anlegen.
KEEP = 100
#: So viele liefert die Glocke.
SHOWN = 30


def _visible_module(user, module: str) -> bool:
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    return module == "core" or (is_enabled(module) and is_allowed(user, module.split(".", 1)[0]))


def _app_path(href: str) -> str:
    """Nur ein Pfad der App - nie eine fremde Adresse (`//…`, `https:`, `javascript:`)."""
    href = (href or "").strip()
    if not href:
        return ""
    if not is_app_path(href, 10_000):
        raise ValueError(f"Eine Meldung verweist nur auf einen Pfad der App, nicht auf {href!r}.")
    return href[:300]


def notify(user, *, module: str, key: str, params: dict | None = None, href: str = "", dedupe: str = ""):
    """Eine Meldung anlegen - `None`, wenn das Modul aus ist, das Konto es nicht sieht oder es sie schon gab."""
    if user is None or not getattr(user, "is_active", False) or not _visible_module(user, module):
        return None
    if not key.startswith(f"{module.split('.', 1)[0]}.") and module != "core":
        raise ValueError(f"Der Schluessel einer Meldung von {module!r} beginnt mit '{module.split('.', 1)[0]}.'.")
    if dedupe and Notification.objects.filter(user=user, module=module, dedupe=dedupe).exists():
        return None
    row = Notification.objects.create(user=user, module=module, key=key[:160], params=dict(params or {}),
                                      href=_app_path(href), dedupe=dedupe[:160])
    stale = Notification.objects.filter(user=user).order_by("-created_at").values_list("pk", flat=True)[KEEP:]
    Notification.objects.filter(pk__in=list(stale)).delete()
    return row


def _shown(user):
    rows = Notification.objects.filter(user=user).order_by("-created_at")
    return [row for row in rows[:SHOWN * 2] if _visible_module(user, row.module)][:SHOWN]


@router.get("")
def list_notifications(request):
    rows = _shown(request.user)
    return {
        "items": [{
            "id": str(row.pk), "module": row.module, "key": row.key, "params": row.params, "href": row.href,
            "created_at": row.created_at.isoformat(), "read": row.read_at is not None,
        } for row in rows],
        "unread": sum(1 for row in rows if row.read_at is None),
    }


@router.post("/read")
def mark_read(request, body: dict = Body(...)):
    """`{"ids": [...]}` oder `{"all": true}` - nur eigene Meldungen."""
    own = Notification.objects.filter(user=request.user, read_at__isnull=True)
    if body.get("all") is True:
        count = own.update(read_at=timezone.now())
        return {"read": count}
    ids = body.get("ids")
    if not isinstance(ids, list) or len(ids) > 200:
        raise HttpError(400, tr("Kennungen als Liste, höchstens 200."))
    try:
        pks = [uuid.UUID(str(i)) for i in ids]
    except ValueError:
        raise HttpError(400, tr("Kennungen als Liste, höchstens 200."))
    return {"read": own.filter(pk__in=pks).update(read_at=timezone.now())}
