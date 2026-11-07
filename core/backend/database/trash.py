"""
Papierkorb (Core 1.3.8) - Loeschen legt eine Zeile beiseite, statt sie zu vernichten.

Eine Tabelle schaltet ihn mit `Table(trash=True)` ein; ihr Modell erbt `Trashable` (Felder
`deleted_at`, `deleted_by`, Migration im Modul). Dann gilt:

- **Ausgeblendet ueberall:** `Model.objects` sieht Geloeschtes nicht - `/api/db`, MCP, Suche, Export,
  Portal, Zaehlungen, Verweise und jeder Code eines Moduls, der `objects` nimmt. Nur `all_objects`
  (Papierkorb, Nummernvergabe, Abgleiche) sieht alles. Verweise von Zeilen anderer Module
  (`ticket.organization`) laufen ueber den Basis-Manager und zeigen weiter auf die Zeile.
- **Loeschen** (`row.delete()`, `QuerySet.delete()`) setzt `deleted_at`/`deleted_by`; `TRASH_WITH`
  nennt Rueckbeziehungen im selben Modul, die mitgehen (Kontakte einer Organisation). Djangos
  `pre_delete`/`post_delete` feuern **nicht** - erst beim endgueltigen Loeschen. Wer es wissen muss,
  hoert auf `trashed` und `restored`.
- **Wiederherstellen** holt die Zeile und was mit ihr (zur selben Zeit) ging, nicht Geloeschtes
  anderer Module. Liegt ein Elternteil (Fremdschluessel) noch im Papierkorb, geht es nicht
  (`TrashConflict`).
- **Endgueltig** (`purge`, `hard_delete`, nach der Frist `purge_expired`) loescht wirklich, mit allen
  Kaskaden und Signalen. `deleting_for_real()` macht jedes Loeschen darin endgueltig (Demo
  zuruecksetzen, Zusammenfuehren).
- **Eindeutigkeit:** Eine Zeile im Papierkorb behaelt ihre Werte - auch die eindeutigen (Nummern,
  Kennungen). Wer Nummern vergibt oder auf Eindeutiges prueft, fragt `all_objects`; so stoesst
  Wiederherstellen nie auf eine vergebene Nummer.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.dispatch import Signal

from core.backend.database.history import TrackedQuerySet

#: Zeilen gingen in den Papierkorb - `sender` das Modell, `ids` ihre Kennungen (Text).
trashed = Signal()
#: Zeilen kamen aus dem Papierkorb zurueck - wie `trashed`.
restored = Signal()

_for_real: ContextVar = ContextVar("modulstack_delete_for_real", default=False)


class TrashConflict(Exception):
    """Wiederherstellen geht nicht - der Satz sagt warum (ein Elternteil liegt im Papierkorb ...)."""


@contextmanager
def deleting_for_real():
    """Jedes Loeschen hierin ist endgueltig - fuer Demo zuruecksetzen und Zusammenfuehren."""
    token = _for_real.set(True)
    try:
        yield
    finally:
        _for_real.reset(token)


def for_real() -> bool:
    return _for_real.get()


class TrashQuerySet(TrackedQuerySet):
    def delete(self):
        if for_real():
            return self.hard_delete()
        return trash_queryset(self)

    delete.alters_data = True
    delete.queryset_only = True

    def hard_delete(self):
        """Wirklich loeschen - mit Kaskaden und `post_delete`."""
        return super().delete()

    hard_delete.alters_data = True

    def trashed(self):
        return self.filter(deleted_at__isnull=False)


class TrashManager(models.Manager.from_queryset(TrashQuerySet)):
    """`objects`: ohne den Papierkorb."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class AllManager(models.Manager.from_queryset(TrashQuerySet)):
    """`all_objects`: mit dem Papierkorb."""


class Trashable(models.Model):
    """
    Eine Zeile mit Papierkorb. Steht in den Basisklassen **vorn**, damit `objects` dieser ist:
    `class Organization(Trashable, Shared, ...)`.
    """

    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True, editable=False)
    deleted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", editable=False)

    objects = TrashManager()
    all_objects = AllManager()

    #: Rueckbeziehungen im selben Modul, die mit in den Papierkorb gehen (`("contacts",)`).
    TRASH_WITH: tuple = ()

    class Meta:
        abstract = True

    @property
    def in_trash(self) -> bool:
        return self.deleted_at is not None

    def delete(self, *args, **kwargs):
        if for_real():
            return super().delete(*args, **kwargs)
        result = trash_queryset(type(self).all_objects.filter(pk=self.pk))
        self.refresh_from_db(fields=["deleted_at", "deleted_by"])
        return result

    def hard_delete(self, *args, **kwargs):
        return super().delete(*args, **kwargs)


# --- Ablegen, zurueckholen, endgueltig ------------------------------------------------------------


def _actor():
    from core.backend.database import history

    return history._actor()


def _children(model):
    """`[(Kindmodell, Feldname)]` aus `TRASH_WITH` - nur Kinder, die selbst einen Papierkorb haben."""
    out = []
    for accessor in getattr(model, "TRASH_WITH", ()):
        relation = model._meta.get_field(accessor)
        child = relation.related_model
        if issubclass(child, Trashable):
            out.append((child, relation.field.name))
    return out


def trash_queryset(queryset) -> tuple[int, dict]:
    """Die Zeilen (und `TRASH_WITH`) in den Papierkorb - Rueckgabe wie `QuerySet.delete`."""
    from django.utils import timezone

    from core.backend.database import history

    model = queryset.model
    ids = [str(pk) for pk in queryset.filter(deleted_at__isnull=True).values_list("pk", flat=True)]
    if not ids:
        return 0, {}
    now, actor = timezone.now(), _actor()
    counts = {}
    gone = []
    with transaction.atomic():
        for child, field in _children(model):
            child_ids = [str(pk) for pk in child.all_objects.filter(**{f"{field}__in": ids}, deleted_at__isnull=True)
                         .values_list("pk", flat=True)]
            if child_ids:
                child.all_objects.filter(pk__in=child_ids).update(deleted_at=now, deleted_by=actor)
                history.record_action(child, child_ids, "deleted")
                counts[child._meta.label] = len(child_ids)
                gone.append((child, child_ids))
        count = model.all_objects.filter(pk__in=ids).update(deleted_at=now, deleted_by=actor)
        history.record_action(model, ids, "deleted")
        counts[model._meta.label] = count
    # Wie `post_delete`: gleich, in der Transaktion des Aufrufers - wer nach aussen meldet, wartet selbst
    # auf das Commit (Webhooks, Abgleiche).
    for child, child_ids in gone:
        trashed.send(sender=child, ids=child_ids)
    trashed.send(sender=model, ids=ids)
    return sum(counts.values()), counts


def _parent_in_trash(model, rows) -> str | None:
    """
    Der Name eines Elternteils, das selbst im Papierkorb liegt - sonst `None`. Elternteil heisst: ein
    Fremdschluessel mit `CASCADE` (ohne die Zeile gaebe es das Kind nicht). Ein loser Verweis
    (`SET_NULL`, der Ansprechpartner einer Organisation) haelt nichts auf.
    """
    for field in model._meta.concrete_fields:
        if not getattr(field, "many_to_one", False) or not issubclass(field.related_model, Trashable):
            continue
        if field.remote_field.on_delete is not models.CASCADE:
            continue
        values = {getattr(row, field.attname) for row in rows} - {None}
        if not values:
            continue
        parent = field.related_model.all_objects.filter(pk__in=values, deleted_at__isnull=False).first()
        if parent is not None:
            return str(parent)
    return None


def restore(model, ids) -> int:
    """
    Zeilen aus dem Papierkorb zurueckholen, mit dem, was zur selben Zeit mit ihnen ging (`TRASH_WITH`).
    `TrashConflict`, wenn ein Elternteil noch im Papierkorb liegt oder ein eindeutiger Wert belegt ist.
    """
    from core.backend.database import history
    from core.backend.i18n import tr

    rows = list(model.all_objects.filter(pk__in=list(ids), deleted_at__isnull=False))
    if not rows:
        return 0
    parent = _parent_in_trash(model, rows)
    if parent:
        raise TrashConflict(tr("Erst „{name}“ aus dem Papierkorb holen.", name=parent))
    restored_ids = [str(row.pk) for row in rows]
    back = []
    try:
        with transaction.atomic():
            count = model.all_objects.filter(pk__in=restored_ids).update(deleted_at=None, deleted_by=None)
            history.record_action(model, restored_ids, "restored")
            for child, field in _children(model):
                for row in rows:
                    child_ids = [str(pk) for pk in child.all_objects.filter(
                        **{field: row.pk}, deleted_at=row.deleted_at).values_list("pk", flat=True)]
                    if child_ids:
                        child.all_objects.filter(pk__in=child_ids).update(deleted_at=None, deleted_by=None)
                        history.record_action(child, child_ids, "restored")
                        back.append((child, child_ids))
    except IntegrityError as error:
        raise TrashConflict(tr("Ein eindeutiger Wert ist inzwischen vergeben.")) from error
    # Erst die Zeile, dann was mit ihr kam - ein Kontakt meldet sich an einer Organisation, die es gibt.
    restored.send(sender=model, ids=restored_ids)
    for child, child_ids in back:
        restored.send(sender=child, ids=child_ids)
    return count


def purge(model, ids) -> int:
    """Zeilen aus dem Papierkorb endgueltig loeschen - nur, was dort liegt."""
    with deleting_for_real(), transaction.atomic():
        deleted, by_model = model.all_objects.filter(pk__in=list(ids), deleted_at__isnull=False).hard_delete()
    return by_model.get(model._meta.label, 0)


def trash_tables() -> dict:
    """`{name: table}` der Tabellen mit Papierkorb."""
    from core.backend import registry

    return {name: table for name, table in registry.all_tables().items() if getattr(table, "trash", False)}


def purge_expired() -> str:
    """Zeitplan `core.trash.purge`: was laenger als `trash_days` im Papierkorb liegt, geht endgueltig."""
    from django.utils import timezone

    from core.backend.platform.models import RecordSettings

    cutoff = timezone.now() - timedelta(days=max(1, RecordSettings.load().trash_days))
    total = 0
    done = set()
    for table in trash_tables().values():
        if table.model in done:
            continue
        done.add(table.model)
        ids = list(table.model.all_objects.filter(deleted_at__lt=cutoff).values_list("pk", flat=True))
        if ids:
            total += purge(table.model, ids)
    return f"{total}"
