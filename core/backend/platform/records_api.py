"""
Verlauf je Feld und Papierkorb (Core 1.3.8) - `/api/history` und `/api/trash`.

**Verlauf** `GET /api/history/<tabelle>/<id>?limit=&before=`: die Aenderungen einer Zeile, neueste
zuerst. Nur Tabellen mit `history=True`, nur wenn das Modul an ist und das Konto es sieht, nur Zeilen,
die `base_queryset` liefert (Unternehmen, Besitz, Teilen - eine fremde Zeile ist 404, auch mit bekannter
Kennung), und ohne Spalten, die das Konto nicht lesen darf (`hidden_columns`). Lesen geht auch mit
einem Schluessel - es ist dasselbe, was `/api/db` von der Zeile zeigt, nur frueher.

**Papierkorb** `/api/trash` - nur mit Sitzung (`SESSION_ONLY`), Oberflaeche unter Einstellungen →
Daten → Papierkorb:

- `GET /api/trash`: die Tabellen mit Papierkorb, in die das Konto schreiben darf, mit Anzahl; dazu die
  Fristen. `GET /api/trash/<tabelle>`: die Zeilen darin (`base_queryset(trashed=True, write=True)`).
- `POST /api/trash/<tabelle>/restore` `{"ids": [...]}`: wiederherstellen - mit Schreibrecht.
- `POST /api/trash/<tabelle>/purge` `{"ids": [...]}`: endgueltig - nur ein Administrator.
- `POST /api/trash/empty` `{"table": …?}`: Papierkorb leeren - Administrator, frisch angemeldet.
- `PUT /api/trash/settings` `{"trash_days", "history_days"}`: die Fristen - Administrator, frisch angemeldet.
"""

from __future__ import annotations

import uuid

from django.http import Http404
from django.utils import translation
from ninja import Body, Router
from ninja.errors import HttpError

from core.backend import registry
from core.backend.i18n import tr

from .models import FieldChange, RecordSettings

history_router = Router()
trash_router = Router()

#: Hoechstens so viele Eintraege je Abruf, und so viele Kennungen je Aufruf.
MAX_ENTRIES = 200
MAX_IDS = 500
#: Grenzen der Fristen in Tagen.
TRASH_DAYS = (1, 365)
HISTORY_DAYS = (30, 3650)


def _table(name: str, user, *, flag: str):
    """Die Tabelle, wenn sie `flag` hat, ihr Modul an ist und das Konto es sieht - sonst 404."""
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    table = registry.all_tables().get(name)
    if table is None or not getattr(table, flag, False):
        raise Http404(tr("Diese Tabelle gibt es nicht."))
    module = registry.table_owner(name) or "core"
    if module != "core" and not (is_enabled(module) and is_allowed(user, module)):
        raise Http404(tr("Diese Tabelle gibt es nicht."))
    return table


def _pk(table, value):
    """Die Kennung in der Form des Schluessels - eine kaputte ist eine Zeile, die es nicht gibt."""
    from django.db.models import UUIDField

    if isinstance(table.model._meta.pk, UUIDField):
        try:
            return uuid.UUID(str(value))
        except (ValueError, TypeError, AttributeError):
            return None
    return value if isinstance(value, (str, int)) and str(value).isdigit() else None


def _label(table, row) -> str:
    columns = getattr(table, "label_columns", ()) or ()
    parts = [str(getattr(row, c, "") or "") for c in columns]
    text = " ".join(p for p in parts if p).strip()
    return (text or str(row))[:200]


def _field_label(table, name: str, field: str, custom: dict) -> str:
    if field.startswith("x_"):
        found = custom.get(field)
        if found is not None:
            english = (translation.get_language() or "de").startswith("en")
            return (found.label_en if english and found.label_en else found.label_de) or field
        return field
    try:
        model_field = table.model._meta.get_field(field[:-3] if field.endswith("_id") else field)
        return str(model_field.verbose_name)
    except Exception:  # noqa: BLE001 - eine Spalte ohne Feld heisst wie sie heisst
        return field


# --- Verlauf --------------------------------------------------------------------------------------


@history_router.get("/{table_name}/{row_id}")
def row_history(request, table_name: str, row_id: str, limit: int = 50, before: int | None = None):
    from core.backend.database.custom_fields import fields_for
    from core.backend.database.db_api import base_queryset, hidden_columns

    table = _table(table_name, request.user, flag="history")
    try:
        hidden = hidden_columns(table, request.user)
    except HttpError as error:
        # Ohne Leserecht gibt es die Tabelle fuer dieses Konto nicht.
        raise Http404(tr("Diese Tabelle gibt es nicht.")) from error
    pk = _pk(table, row_id)
    if pk is None or not base_queryset(table, request.user).filter(pk=pk).exists():
        raise Http404(tr("Diese Zeile gibt es nicht."))
    limit = max(1, min(int(limit or 50), MAX_ENTRIES))
    entries = FieldChange.objects.filter(table=table_name, row_id=str(pk)).select_related("actor")
    if hidden:
        entries = entries.exclude(field__in=hidden)
    if before:
        entries = entries.filter(id__lt=before)
    found = list(entries.order_by("-at", "-id")[: limit + 1])
    custom = {f.name: f for f in fields_for(table_name)} if table.customizable else {}
    out = []
    for entry in found[:limit]:
        actor = entry.actor.get_username() if entry.actor is not None else entry.actor_name
        out.append({
            "id": entry.id, "at": entry.at.isoformat(), "action": entry.action, "field": entry.field,
            "label": _field_label(table, table_name, entry.field, custom) if entry.field else "",
            "old": entry.old, "new": entry.new, "actor": actor or "", "via": entry.via,
        })
    return {"entries": out, "more": len(found) > limit, "days": RecordSettings.load().history_days}


# --- Papierkorb -----------------------------------------------------------------------------------


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Endgültig löscht nur ein Administrator."))


def _writable(name: str, table, user) -> bool:
    from core.backend.database.db_api import writable_table

    return writable_table(table, user)


def _trash_table(name: str, user):
    """Eine Tabelle mit Papierkorb, in die das Konto schreiben darf - sonst 404."""
    table = _table(name, user, flag="trash")
    if not _writable(name, table, user):
        raise Http404(tr("Diese Tabelle gibt es nicht."))
    return table


def _ids(body) -> list:
    ids = body.get("ids") if isinstance(body, dict) else None
    if not isinstance(ids, list) or not ids or len(ids) > MAX_IDS:
        raise HttpError(400, tr("Kennungen als Liste, höchstens {max}.", max=MAX_IDS))
    return ids


def _in_trash(table, user, ids) -> list:
    """Die Kennungen davon, die im Papierkorb liegen und die das Konto erreicht."""
    from core.backend.database.db_api import base_queryset

    pks = [pk for pk in (_pk(table, value) for value in ids) if pk is not None]
    return list(base_queryset(table, user, write=True, trashed=True).filter(pk__in=pks)
                .values_list("pk", flat=True))


def _settings_out(request) -> dict:
    found = RecordSettings.load()
    return {"trash_days": found.trash_days, "history_days": found.history_days, "admin": request.user.is_staff}


@trash_router.get("")
def trash_overview(request):
    from core.backend.database.db_api import base_queryset
    from core.backend.database.trash import trash_tables
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    tables = []
    for name, table in trash_tables().items():
        module = registry.table_owner(name) or "core"
        if module != "core" and not (is_enabled(module) and is_allowed(request.user, module)):
            continue
        if not _writable(name, table, request.user):
            continue
        count = base_queryset(table, request.user, write=True, trashed=True).count()
        tables.append({"name": name, "label": table.label, "module": module, "count": count})
    return {"tables": tables, **_settings_out(request)}


@trash_router.post("/{table_name}/restore")
def trash_restore(request, table_name: str, body: dict = Body(...)):
    from core.backend.database.actor import acting_as
    from core.backend.database.trash import TrashConflict, restore

    table = _trash_table(table_name, request.user)
    ids = _in_trash(table, request.user, _ids(body))
    try:
        with acting_as(request.user):
            count = restore(table.model, ids)
    except TrashConflict as error:
        raise HttpError(409, str(error)) from error
    return {"restored": count}


@trash_router.post("/{table_name}/purge")
def trash_purge(request, table_name: str, body: dict = Body(...)):
    from core.backend.database.actor import acting_as
    from core.backend.database.trash import purge

    table = _trash_table(table_name, request.user)
    _require_admin(request)
    ids = _in_trash(table, request.user, _ids(body))
    with acting_as(request.user):
        return {"deleted": purge(table.model, ids)}


@trash_router.post("/empty")
def trash_empty(request, body: dict = Body(...)):
    """Den Papierkorb leeren - alle Tabellen oder `table`. Administrator, frisch angemeldet."""
    from core.backend.accounts.reauth import require_recent_login
    from core.backend.database.actor import acting_as
    from core.backend.database.db_api import base_queryset
    from core.backend.database.trash import purge, trash_tables

    _require_admin(request)
    require_recent_login(request)
    wanted = body.get("table") if isinstance(body, dict) else None
    names = [wanted] if wanted else list(trash_tables())
    deleted = 0
    with acting_as(request.user):
        for name in names:
            try:
                table = _trash_table(str(name), request.user)
            except Http404:
                if wanted:
                    raise
                continue
            ids = list(base_queryset(table, request.user, write=True, trashed=True).values_list("pk", flat=True))
            if ids:
                deleted += purge(table.model, ids)
    return {"deleted": deleted}


@trash_router.put("/settings")
def trash_settings(request, body: dict = Body(...)):
    """
    Die Fristen - Administrator, frisch angemeldet: eine kuerzere Frist loescht beim naechsten Lauf des
    Zeitplans endgueltig, sie ist so heikel wie „Papierkorb leeren“ (Review 29.10.2026).
    """
    from core.backend.accounts.reauth import require_recent_login

    _require_admin(request)
    require_recent_login(request)
    found = RecordSettings.load()
    for key, (low, high) in (("trash_days", TRASH_DAYS), ("history_days", HISTORY_DAYS)):
        if key not in body:
            continue
        value = body[key]
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise HttpError(400, tr("{key}: eine Zahl von {low} bis {high}.", key=key, low=low, high=high))
        setattr(found, key, value)
    found.save()
    return _settings_out(request)


# Nach `/empty` und `/settings`: sonst nimmt Django die feste Adresse fuer einen Tabellennamen (405).
@trash_router.get("/{table_name}")
def trash_rows(request, table_name: str, offset: int = 0, limit: int = 50):
    from core.backend.database.db_api import base_queryset

    table = _trash_table(table_name, request.user)
    queryset = base_queryset(table, request.user, write=True, trashed=True).select_related("deleted_by")
    total = queryset.count()
    offset, limit = max(0, int(offset or 0)), max(1, min(int(limit or 50), MAX_ENTRIES))
    rows = []
    for row in queryset.order_by("-deleted_at")[offset: offset + limit]:
        rows.append({
            "id": str(row.pk), "label": _label(table, row), "deleted_at": row.deleted_at.isoformat(),
            "deleted_by": row.deleted_by.get_username() if row.deleted_by is not None else "",
        })
    return {"rows": rows, "total": total}
