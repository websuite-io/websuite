"""
Freigaben einer Zeile fuer Gruppen - `/api/shares` (Core 1.3.8, Teilen mit Gruppen).

`GET /api/shares/<tabelle>/<id>`: was das Konto an der Zeile darf (`owner`, `write`, `read`), dazu fuer
den Besitzer die Freigaben und die Gruppen, die er waehlen kann. `PUT` mit `{"shares": [{"group": …,
"level": "read"|"write"}]}` ersetzt die Freigaben - nur der Besitzer.

- **Nur teilbare Tabellen** (`Table(sharable=True)`), nur Zeilen, die das Konto ueberhaupt sieht
  (`base_queryset`) - sonst 404, ohne zu verraten, ob es die Zeile gibt.
- **Waehlbar** sind die Gruppen, in denen der Besitzer selbst ist; ein Administrator waehlt jede.
  Eine schon bestehende Freigabe darf stehen bleiben (oder auf „lesen“ sinken), auch wenn der Besitzer
  die Gruppe verlassen hat - hochstufen auf „schreiben“ nur, wenn er die Gruppe noch waehlen darf.
- **Freigaben haengen am Namen der Gruppe:** wird sie umbenannt, wandern sie mit; wird sie geloescht,
  gehen sie mit (`on_group_saved`, `on_group_deleted`) - eine neue Gruppe gleichen Namens erbt nichts.
- **Nur mit Sitzung** (`SESSION_ONLY`): Teilen ist Oberflaeche - ein Schluessel gibt nichts frei.
- **Das Modul muss an sein** und das Konto es sehen duerfen - wie in `/api/db`.

Was eine Freigabe in `/api/db` bewirkt, steht in `database/sharing.py`.
"""

import uuid

from django.contrib.auth.models import Group
from django.db import transaction
from django.http import Http404
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend import registry
from core.backend.i18n import tr

from .models import Share

router = Router(auth=django_auth)

#: Mehr Freigaben braucht keine Zeile - und mehr waere ein Fehler oder ein Angriff.
MAX_SHARES = 50


def _row(request, table_name: str, row_id: str):
    """Die teilbare Zeile, die das Konto sieht - sonst 404 (auch fuer eine fremde Zeile)."""
    from core.backend.database.db_api import base_queryset
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    table = registry.all_tables().get(table_name)
    if table is None or not table.sharable:
        raise Http404(tr("Diese Tabelle gibt es nicht."))
    module = registry.table_owner(table_name) or "core"
    if module != "core" and not (is_enabled(module) and is_allowed(request.user, module)):
        raise Http404(tr("Diese Tabelle gibt es nicht."))
    try:
        pk = uuid.UUID(str(row_id))
    except ValueError:
        raise Http404(tr("Diese Zeile gibt es nicht."))
    row = base_queryset(table, request.user).filter(pk=pk).first()
    if row is None:
        raise Http404(tr("Diese Zeile gibt es nicht."))
    return row


def choosable_groups(user) -> list[str]:
    """Die Gruppen, fuer die dieses Konto freigeben darf: seine eigenen, ein Administrator alle."""
    if user.is_staff:
        return list(Group.objects.order_by("name").values_list("name", flat=True))
    return sorted(user.groups.values_list("name", flat=True))


def _state(request, table_name: str, row) -> dict:
    level = getattr(row, "_computed_share_level", None) or ("owner" if row.user_id == request.user.pk else "read")
    if level != "owner":
        # Wer nur Mitglied ist, erfaehrt, was er darf und wem die Zeile gehoert - nicht, wer sie noch sieht.
        return {"level": level, "owner": row.user.get_username(), "shares": [], "groups": []}
    shares = Share.objects.filter(table=table_name, row_id=row.pk).order_by("group")
    return {
        "level": "owner",
        "owner": row.user.get_username(),
        "shares": [{"group": s.group, "level": s.level} for s in shares],
        "groups": choosable_groups(request.user),
    }


def on_group_saved(sender, instance, **kwargs):
    """Vor dem Speichern einer Gruppe: heisst sie anders als vorher, wandern ihre Freigaben mit."""
    if not instance.pk:
        return
    before = sender.objects.filter(pk=instance.pk).values_list("name", flat=True).first()
    if before and before != instance.name:
        Share.objects.filter(group=before).update(group=instance.name)


def on_group_deleted(sender, instance, **kwargs):
    """Eine geloeschte Gruppe nimmt ihre Freigaben mit - sonst erbte eine neue gleichen Namens sie."""
    Share.objects.filter(group=instance.name).delete()


@router.get("/{table_name}/{row_id}")
def get_shares(request, table_name: str, row_id: str):
    return _state(request, table_name, _row(request, table_name, row_id))


@router.put("/{table_name}/{row_id}")
def set_shares(request, table_name: str, row_id: str, body: dict = Body(...)):
    row = _row(request, table_name, row_id)
    if row.user_id != request.user.pk:
        raise HttpError(403, tr("Teilen darf nur, wem die Zeile gehört."))
    wanted = body.get("shares")
    if not isinstance(wanted, list) or len(wanted) > MAX_SHARES:
        raise HttpError(400, tr("Freigaben als Liste, höchstens {max}.", max=MAX_SHARES))
    existing = {s.group: s for s in Share.objects.filter(table=table_name, row_id=row.pk)}
    choosable = set(choosable_groups(request.user))
    allowed = choosable | set(existing)
    cleaned: dict[str, str] = {}
    for entry in wanted:
        if not isinstance(entry, dict):
            raise HttpError(400, tr("Eine Freigabe hat eine Gruppe und eine Stufe."))
        group = str(entry.get("group") or "").strip()
        level = entry.get("level")
        if level not in (Share.READ, Share.WRITE):
            raise HttpError(400, tr("Stufe „read“ oder „write“."))
        if group not in allowed:
            raise HttpError(400, tr("Für die Gruppe „{group}“ kannst du nicht freigeben.", group=group[:80]))
        if group not in choosable and level == Share.WRITE and existing[group].level != Share.WRITE:
            raise HttpError(400, tr("Für die Gruppe „{group}“ kannst du nicht freigeben.", group=group[:80]))
        cleaned[group] = level
    with transaction.atomic():
        for group, share in existing.items():
            if group not in cleaned:
                share.delete()
        for group, level in cleaned.items():
            share = existing.get(group)
            if share is None:
                Share.objects.create(table=table_name, row_id=row.pk, group=group, level=level,
                                     created_by=request.user)
            elif share.level != level:
                share.level = level
                share.save(update_fields=["level"])
    return _state(request, table_name, _row(request, table_name, row_id))
