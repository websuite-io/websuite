"""
Verlauf je Feld (Core 1.3.8) - wer hat was wann auf welchem Weg geaendert.

Eine Tabelle schaltet ihn mit `Table(history=True)` ein. Erfasst wird **am Modell**, nicht an einem
Endpunkt - so geht kein Weg daran vorbei:

- `save()` (jede API, MCP, Import, Sicherung, Automation, Code eines Moduls): `pre_save` liest den
  alten Stand der verfolgten Spalten, `post_save` vergleicht (`on_pre_save`, `on_post_save`).
- `QuerySet.update()` und damit `bulk_update` (Massenaenderung, Abgleiche): ohne Signale in Django -
  darum verlangt `history=True` den `TrackedQuerySet` am Modell, der vorher und nachher liest
  (`tracked_update`).
- Zusatzfelder (`x_…`): `custom_fields.write_values` meldet alt und neu (`custom_changes`).
- Papierkorb: `trash.py` meldet „geloescht“ und „wiederhergestellt“ (`record_action`).

Nicht erfasst: `bulk_create` (nur „angelegt“ fehlt dann), was der Server setzt (`readonly`),
abgeleitete und berechnete Spalten (der Stand je Unternehmen gehoert nicht an die gemeinsame Zeile),
Spalten mit Namen wie Passwort, Token, Geheimnis, Schluessel, und `Table.history_exclude`.

**Der Weg** (`via`): was `acting_as(..., via=…)`/`writing_via` setzt (MCP, Import, Automation,
Sicherung); sonst die Anfrage - mit Schluessel `api`, mit Sitzung `ui`; ohne Anfrage `system`.

**Lesen** nur ueber `/api/history` (`platform/history_api.py`): Leserecht auf die Zeile
(`base_queryset` - Unternehmen, Teilen, Besitz) und je Spalte (`hidden_columns`).

**Aufbewahrung:** `RecordSettings.history_days` (zwei Jahre), Zeitplan `core.history.cleanup`.
Geht eine Zeile endgueltig, geht ihr Verlauf mit (`on_post_delete`).
"""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import models

from core.backend.database.models import OwnedQuerySet

#: Laenger wird ein Wert nicht gespeichert - der Verlauf ist kein zweites Archiv.
MAX_VALUE = 500
#: Was nie in den Verlauf kommt, gleich in welcher Tabelle.
SECRET = re.compile(r"(passw|secret|geheim|token|api_?key|private_?key|credential|signing)", re.I)
#: Was der Server setzt oder der Papierkorb fuehrt.
SKIP = {"id", "user", "created_at", "updated_at", "deleted_at", "deleted_by"}
#: Die Wege, die der Verlauf kennt.
VIAS = ("ui", "api", "mcp", "import", "automation", "restore", "system")

_request: ContextVar = ContextVar("modulstack_history_request", default=None)


class RequestMiddleware:
    """Merkt sich die Anfrage, damit der Verlauf Konto und Weg (Sitzung oder Schluessel) kennt."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _request.set(request)
        try:
            return self.get_response(request)
        finally:
            _request.reset(token)


class TrackedQuerySet(OwnedQuerySet):
    """Ein QuerySet, dessen `update()` im Verlauf landet - Pflicht fuer `Table(history=True)`."""

    def update(self, **kwargs):
        parent = super()
        return tracked_update(self, kwargs, lambda: parent.update(**kwargs))


# --- Welche Tabellen, welche Spalten ---------------------------------------------------------------

_cache: dict = {"size": -1, "by_model": {}}


def tracking(model) -> list[tuple[str, object]]:
    """Die Tabellen mit Verlauf, unter denen dieses Modell angemeldet ist: `[(name, table)]`."""
    from core.backend import registry

    size = len(registry.TABLES)
    if _cache["size"] != size:
        by_model: dict = {}
        for name, table in registry.all_tables().items():
            if getattr(table, "history", False):
                by_model.setdefault(table.model, []).append((name, table))
        _cache.update(size=size, by_model=by_model, fields={})
    return _cache["by_model"].get(model, [])


def forget() -> None:
    """Nach dem Anmelden von Tabellen im Test - der Zwischenspeicher rechnet neu."""
    _cache["size"] = -1


def tracked_fields(table) -> dict:
    """`{attname: Feld}` der Spalten, die der Verlauf festhaelt."""
    cached = _cache.setdefault("fields", {})
    key = id(table)
    if key in cached:
        return cached[key]
    columns = set(table.columns)
    skipped = set(table.readonly) | set(table.column_source) | set(table.annotated) | set(table.history_exclude)
    out = {}
    for field in table.model._meta.concrete_fields:
        if field.primary_key or field.name in SKIP:
            continue
        if field.attname not in columns and field.name not in columns:
            continue
        if field.attname in skipped or field.name in skipped:
            continue
        if SECRET.search(field.name):
            continue
        out[field.attname] = field
    cached[key] = out
    return out


def enabled(name: str) -> bool:
    from core.backend import registry

    table = registry.TABLES.get(name)
    return bool(table is not None and getattr(table, "history", False))


def _fits(table, values: dict) -> bool:
    """Gehoert die Zeile zu dieser Tabelle? Mehrere Namen teilen ein Modell (`Table.fixed`)."""
    return all(values.get(key) == value for key, value in (table.fixed or {}).items())


# --- Wer, auf welchem Weg ---------------------------------------------------------------------------


def _actor():
    from core.backend.database.actor import current_actor

    actor = current_actor()
    if actor is None:
        request = _request.get()
        user = getattr(request, "user", None) if request is not None else None
        if user is not None and getattr(user, "is_authenticated", False):
            actor = user
    return actor if actor is not None and getattr(actor, "pk", None) else None


def current_way() -> str:
    from core.backend.database.actor import current_via

    via = current_via()
    if via:
        return via if via in VIAS else "system"
    request = _request.get()
    if request is None:
        return "system"
    return "api" if getattr(request, "api_key", None) is not None else "ui"


def text(value, field=None) -> str:
    """Ein Wert als kurzer Text - Verweise als Name statt Kennung, gekuerzt auf `MAX_VALUE`."""
    if value is None or value == "":
        return ""
    if field is not None and getattr(field, "many_to_one", False):
        target = field.related_model._base_manager.filter(pk=value).first()
        if target is not None:
            value = target.get_username() if hasattr(target, "get_username") else str(target)
    if isinstance(value, bool):
        value = "true" if value else "false"
    elif isinstance(value, (datetime, date)):
        value = value.isoformat()
    elif isinstance(value, (uuid.UUID, Decimal)):
        value = str(value)
    elif isinstance(value, models.fields.files.FieldFile):
        value = value.name or ""
    elif not isinstance(value, str):
        import json

        try:
            value = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        except (TypeError, ValueError):
            value = str(value)
    return value if len(value) <= MAX_VALUE else value[: MAX_VALUE - 1] + "…"


def _same(old, new) -> bool:
    if old == new:
        return True
    # `None` und leer sind fuer Menschen dasselbe; Zahlen und Kennungen als Text verglichen.
    return text(old) == text(new)


# --- Schreiben --------------------------------------------------------------------------------------


def _entry(name: str, row_id, action: str, field: str = "", old: str = "", new: str = "", *, actor=None, via=None,
           at=None):
    from django.utils import timezone

    from core.backend.platform.models import FieldChange

    return FieldChange(
        at=at or timezone.now(), table=name, row_id=str(row_id), action=action, field=field, old=old, new=new,
        actor=actor, actor_name=(actor.get_username()[:150] if actor is not None else ""), via=via or "system",
    )


def _save(entries: list) -> None:
    if entries:
        from core.backend.platform.models import FieldChange

        FieldChange.objects.bulk_create(entries, batch_size=500)


def record_action(model, ids, action: str) -> None:
    """„angelegt“, „geloescht“, „wiederhergestellt“ fuer Zeilen eines Modells (`trash.py`)."""
    tables = tracking(model)
    if not tables or not ids:
        return
    actor, via = _actor(), current_way()
    entries = []
    rows = None
    if any(t.fixed for _, t in tables):
        keys = sorted({k for _, t in tables for k in (t.fixed or {})})
        rows = {str(r["pk"]): r for r in model._base_manager.filter(pk__in=list(ids)).values("pk", *keys)}
    for row_id in ids:
        for name, table in tables:
            if rows is not None and not _fits(table, rows.get(str(row_id), {})):
                continue
            entries.append(_entry(name, row_id, action, actor=actor, via=via))
    _save(entries)


def on_pre_save(sender, instance, raw=False, **kwargs) -> None:
    if raw or instance._state.adding or instance.pk is None:
        return
    tables = tracking(sender)
    if not tables:
        return
    names = sorted({att for _, table in tables for att in tracked_fields(table)})
    if names:
        instance._history_before = sender._base_manager.filter(pk=instance.pk).values(*names).first()


def on_post_save(sender, instance, created=False, raw=False, **kwargs) -> None:
    if raw:
        return
    tables = tracking(sender)
    if not tables:
        return
    before = instance.__dict__.pop("_history_before", None)
    values = {key: getattr(instance, key, None) for _, t in tables for key in (t.fixed or {})}
    actor, via = _actor(), current_way()
    entries = []
    for name, table in tables:
        if not _fits(table, values):
            continue
        if created:
            entries.append(_entry(name, instance.pk, "created", actor=actor, via=via))
            continue
        if before is None:
            continue
        for att, field in tracked_fields(table).items():
            old, new = before.get(att), getattr(instance, att, None)
            if not _same(old, new):
                entries.append(_entry(name, instance.pk, "changed", att,
                                      text(old, field), text(new, field), actor=actor, via=via))
    _save(entries)


def on_post_delete(sender, instance, **kwargs) -> None:
    """Geht eine Zeile endgueltig, geht ihr Verlauf mit - Loeschen heisst loeschen."""
    tables = tracking(sender)
    if tables and instance.pk is not None:
        from core.backend.platform.models import FieldChange

        FieldChange.objects.filter(table__in=[name for name, _ in tables], row_id=str(instance.pk)).delete()


def tracked_update(queryset, kwargs: dict, do_update):
    """`QuerySet.update(**kwargs)` mit Verlauf - vorher und nachher lesen, nur verfolgte Spalten."""
    tables = tracking(queryset.model)
    if not tables:
        return do_update()
    fields = {}
    for _, table in tables:
        for att, field in tracked_fields(table).items():
            if att in kwargs or field.name in kwargs:
                fields[att] = field
    if not fields:
        return do_update()
    keys = sorted({k for _, t in tables for k in (t.fixed or {})})
    names = sorted(fields)
    before = {row["pk"]: row for row in queryset.values("pk", *names, *keys)}
    count = do_update()
    if not before:
        return count
    model = queryset.model
    after = {row["pk"]: row for row in model._base_manager.filter(pk__in=list(before)).values("pk", *names)}
    actor, via = _actor(), current_way()
    entries = []
    for pk, old_row in before.items():
        new_row = after.get(pk)
        if new_row is None:
            continue
        for name, table in tables:
            if not _fits(table, old_row):
                continue
            mine = tracked_fields(table)
            for att in names:
                if att not in mine or _same(old_row.get(att), new_row.get(att)):
                    continue
                field = fields[att]
                entries.append(_entry(name, pk, "changed", att,
                                      text(old_row.get(att), field), text(new_row.get(att), field),
                                      actor=actor, via=via))
    _save(entries)
    return count


def custom_before(row_pk, cleaned: dict):
    """Vor dem Schreiben von Zusatzfeldern: der alte Stand - `None`, wenn keine Tabelle Verlauf hat."""
    if not cleaned or getattr(cleaned, "creating", False):
        return None
    fields = [field for field in cleaned if enabled(field.table)]
    if not fields:
        return None
    from core.backend.database.custom_fields import column_of, to_json
    from core.backend.platform.models import CustomFieldValue

    stored = {v.field_id: v for v in CustomFieldValue.objects.filter(field__in=fields, row_id=row_pk)}
    return {field: to_json(field, getattr(stored[field.id], column_of(field.kind))) if field.id in stored else None
            for field in fields}


def custom_changes(row_pk, cleaned: dict, before) -> None:
    """Nach dem Schreiben: je geaendertem Zusatzfeld ein Eintrag."""
    if not before:
        return
    from core.backend.database.custom_fields import to_json

    actor, via = _actor(), current_way()
    entries = []
    for field, old in before.items():
        new = to_json(field, cleaned.get(field))
        if not _same(old, new):
            entries.append(_entry(field.table, row_pk, "changed", field.name, text(old), text(new),
                                  actor=actor, via=via))
    _save(entries)


# --- Aufbewahrung -----------------------------------------------------------------------------------


def cleanup() -> str:
    """Zeitplan `core.history.cleanup`: was aelter ist als `history_days`, geht."""
    from django.utils import timezone

    from core.backend.platform.models import FieldChange, RecordSettings

    days = RecordSettings.load().history_days
    deleted, _ = FieldChange.objects.filter(at__lt=timezone.now() - timedelta(days=max(1, days))).delete()
    return f"{deleted}"


def watch(model) -> None:
    """
    Die Signale fuer ein Modell mit Verlauf - aus `Table(history=True)` heraus, je Modell einmal. Nur fuer
    dieses Modell: ein `post_delete` ohne `sender` naehme jedem anderen Modell Djangos schnelles Loeschen
    (die Ereignisse, die Sitzungen ... muessten Zeile fuer Zeile geladen werden).
    """
    from django.db.models.signals import post_delete, post_save, pre_save

    label = model._meta.label_lower
    pre_save.connect(on_pre_save, sender=model, dispatch_uid=f"core_history_pre_save_{label}", weak=False)
    post_save.connect(on_post_save, sender=model, dispatch_uid=f"core_history_post_save_{label}", weak=False)
    post_delete.connect(on_post_delete, sender=model, dispatch_uid=f"core_history_post_delete_{label}", weak=False)


def connect() -> None:
    """Im Start des Core (`platform/apps.py`): was schon angemeldet ist - den Rest meldet `Table` selbst."""
    from core.backend import registry

    for table in registry.all_tables().values():
        if getattr(table, "history", False):
            watch(table.model)
