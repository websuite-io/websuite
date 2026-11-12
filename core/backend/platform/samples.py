"""
Beispieldaten im Betrieb (Core 1.3.8, Onboarding - `docs/roadmap/v1-3-8/onboarding.md`).

Ein Administrator laesst in der Checkliste eines Moduls Beispieldaten anlegen, damit eine leere Installation
nicht leer aussieht - und entfernt sie spaeter mit einem Knopf. Angelegt wird mit dem Demo-Anbieter des Moduls
(`register_demo_data`), aber **auf einer produktiven Instanz** - darum strenger als die Demo:

- **Nur Neues in den eigenen Tabellen.** Jede schreibende Abfrage geht durch eine Pruefung
  (`connection.execute_wrapper`): einfuegen und aendern nur in den Tabellen der Django-App des Moduls (und im
  Verlauf je Feld), loeschen nie. Will der Anbieter mehr - Konten mit bekannten Passwoertern (Portal),
  Einstellungen anderer Konten (Dashboard), Verbindungen (Mail) -, bricht es ab und wird zurueckgerollt
  (`SampleRefused`). Auch eine bestehende Zeile der eigenen Tabellen aendert er nicht (`post_save`), und nichts
  laeuft nach dem Speichern weiter (`transaction.on_commit` - das liefe ausserhalb der Pruefung).
- **Ruhig.** Keine Ereignisse an Regeln und Webhooks (`events.muted`), nichts in den Ereignisspeicher
  (`event_log.paused`) - zurueckdatierte Demo-Ereignisse verfaelschten sonst die Kennzahlen. Nichts geht nach
  aussen (`practice.sealed`, wie beim Ueben: kein HTTP, keine Mail).
- **Aufgezeichnet.** Was entstand, steht als Liste (Modell -> Kennungen); `remove` loescht genau das, endgueltig
  und nichts anderes. Was jemand an einem Beispiel geaendert hat, geht mit; was daran neu haengt, nach den
  Regeln der Datenbank (Kaskade).
- **Angelegt vom Dienstkonto „Beispieldaten“.** Der Anbieter legt als der Administrator an (zustaendig darf nur
  das Team sein), im Unternehmen, das er gerade sieht; danach traegt jede neue Zeile im Feld `user` (wer sie
  angelegt hat, `Owned`) das Dienstkonto (`accounts/service_accounts.py` - ohne Anmeldung, ohne Schluessel). So
  hakt kein Beispiel die ersten Schritte eines Menschen ab - die Pruefungen der Module fragen „hat dieses Konto
  ... angelegt“ -, und man sieht, woher es kommt.
"""

from __future__ import annotations

import contextlib
import logging
import re
import threading

from django.apps import apps
from django.db import connection, transaction
from django.db.models.signals import post_save

from core.backend import registry
from core.backend.i18n import tr

log = logging.getLogger(__name__)

#: Wem die Beispiele gehoeren - ein Dienstkonto mit diesem Namen.
ACCOUNT = "Beispieldaten"

#: Hoechstens so viele Zeilen je Modul - eine Probe, kein Leistungstest.
MAX_ROWS = 20_000

#: Was ohne Pruefung des Ziels durchgeht - lesen und die Sicherungspunkte der Transaktion. Alles andere ist ein
#: Schreiben: erlaubt nur `INSERT INTO` und `UPDATE` auf die eigenen Tabellen (eine Positivliste, kein Verbot einzelner
#: Befehle - `WITH ... DELETE`, `TRUNCATE`, `DROP` kommen so nicht durch).
_READ = re.compile(r"^\s*(SELECT|SAVEPOINT|RELEASE\s+SAVEPOINT|ROLLBACK\s+TO\s+SAVEPOINT)\b", re.I)
_WRITE = re.compile(r'^\s*(INSERT\s+INTO|UPDATE)\s+["`]?([\w.]+)["`]?(\s|\(|$)', re.I)
#: Immer nur ein Anlegen zugleich - die Aufzeichnung haengt kurz an `QuerySet.bulk_create`.
_one_at_a_time = threading.Lock()


class SampleRefused(Exception):
    """Fuer dieses Modul gibt es keine Beispieldaten im Betrieb - nichts wurde angelegt."""


def app_label(module: str) -> str:
    return module.replace(".", "_")


def _models(module: str) -> list:
    try:
        config = apps.get_app_config(app_label(module))
    except LookupError:
        return []
    return [m for m in config.get_models() if m._meta.managed and not m._meta.proxy]


def offered(module: str) -> bool:
    """Bietet das Modul Beispieldaten an? Es hat einen Demo-Anbieter und eigene Tabellen."""
    return module in registry.DEMO_DATA and bool(_models(module))


def _tables(models) -> set[str]:
    tables = set()
    for model in models:
        tables.add(model._meta.db_table)
        for field in model._meta.local_many_to_many:
            tables.add(field.remote_field.through._meta.db_table)
    return tables


def _history_model():
    from .models import FieldChange

    return FieldChange


def _manager(model):
    return getattr(model, "all_objects", model._default_manager)


@contextlib.contextmanager
def _guard(tables: set[str], models: list, history_table: str):
    """
    Schreiben nur in `tables` (und Einfuegen in den Verlauf), nie loeschen, keine bestehende Zeile aendern - und
    aufzeichnen, was **dieser** Ablauf anlegt (`post_save` mit `created`, `bulk_create`), nur im eigenen Thread. Kein
    Vergleich der ganzen Tabelle vorher/nachher: der saehe auch, was ein Kollege zur selben Zeit speichert.

    Eine Pruefung gegen Versehen eines Anbieters (Code eines Moduls, also vertraut), keine Grenze gegen Absicht:
    `QuerySet.update()` auf eigene Tabellen etwa sieht sie nicht als „bestehende Zeile“.
    """
    from django.db.models.query import QuerySet

    mine = threading.get_ident()
    wanted = set(models)
    created: dict = {model: set() for model in models}

    def check(execute, sql, params, many, context):
        text = sql or ""
        if not _READ.match(text):
            found = _WRITE.match(text)
            table = found.group(2).split(".")[-1] if found else ""
            verb = found.group(1).split()[0].upper() if found else ""
            if not found or not (table in tables or (verb == "INSERT" and table == history_table)):
                raise SampleRefused(table or text.split(None, 1)[0][:20] if text.strip() else "?")
        return execute(sql, params, many, context)

    def saved(sender, instance, created_now, raw=False, **kwargs):
        if threading.get_ident() != mine:
            return
        if sender in wanted and created_now:
            created[sender].add(str(instance.pk))
        elif sender in wanted and str(instance.pk) not in created[sender]:
            raise SampleRefused(sender._meta.db_table)

    original = QuerySet.bulk_create

    def bulk_create(self, objs, *args, **kwargs):
        objs = list(objs)
        out = original(self, objs, *args, **kwargs)
        if threading.get_ident() == mine and self.model in wanted:
            created[self.model].update(str(o.pk) for o in out if o.pk is not None)
        return out

    def on_save(sender, instance, created, raw=False, **kwargs):
        saved(sender, instance, created, raw=raw)

    with _one_at_a_time:
        post_save.connect(on_save, dispatch_uid="modulstack-samples", weak=False)
        QuerySet.bulk_create = bulk_create
        try:
            with connection.execute_wrapper(check):
                yield created
        finally:
            QuerySet.bulk_create = original
            post_save.disconnect(dispatch_uid="modulstack-samples")


def _hand_over(model, keys, user, owner) -> None:
    """Wer die neuen Zeilen angelegt hat (`user`, Konvention von `Owned`): das Dienstkonto statt des Administrators."""
    try:
        field = model._meta.get_field("user")
    except Exception:  # noqa: BLE001 - FieldDoesNotExist: das Modell kennt keinen Ersteller
        return
    from django.contrib.auth import get_user_model

    # `request.user` ist ein `SimpleLazyObject` - verglichen wird mit dem Modell der Konten, gefiltert ueber die Kennung.
    if getattr(field, "related_model", None) is not get_user_model():
        return
    _manager(model).filter(pk__in=keys, user_id=user.pk).update(user=owner)


def create(module: str, user, results: dict | None = None) -> dict:
    """
    Die Beispieldaten eines Moduls anlegen, fuer `user` (Administrator, sein Unternehmen) - `results`: was die Beispieldaten anderer
    Module zurueckgaben (das CRM vor den Tickets). Gibt `{"rows": {"app.modell": [kennungen]}, "result": ..., "count"}`
    zurueck; `SampleRefused`, wenn der Anbieter mehr will als die eigenen Tabellen (dann ist nichts angelegt).
    """
    from core.backend.accounts import service_accounts
    from core.backend.database.companies import creation_company

    from .demo import DemoContext
    from .event_log import paused
    from .events import muted
    from .practice import sealed

    entry = registry.DEMO_DATA.get(module)
    models = _models(module)
    if entry is None or not models:
        raise SampleRefused(module)
    history = _history_model()
    company = creation_company(user)
    history_before = _manager(history).order_by("-pk").values_list("pk", flat=True).first() or 0
    with muted(), paused(), sealed(), transaction.atomic():
        owner = service_accounts.ensure(ACCOUNT, created_by=user)
        context = DemoContext(admin=user, team=user, companies=[company], results=dict(results or {}))
        with _guard(_tables(models), models, history._meta.db_table) as made:
            waiting = len(connection.run_on_commit)
            try:
                result = entry.create(context)
            except SampleRefused:
                raise
            except Exception as error:  # noqa: BLE001 - ein Anbieter, der fuer die Demo gebaut ist, scheitert hier
                log.warning("Beispieldaten von %s: %s", module, type(error).__name__)
                raise SampleRefused(module) from error
            if len(connection.run_on_commit) > waiting:
                # Was nach dem Speichern liefe (`transaction.on_commit`), liefe ausserhalb der Pruefung.
                raise SampleRefused(module)
        rows = {}
        for model in models:
            # Nur, was es noch gibt - ein Anbieter darf Angelegtes in derselben Transaktion verwerfen.
            new = sorted(str(pk) for pk in _manager(model).filter(pk__in=list(made[model])).values_list("pk", flat=True))
            if new:
                rows[model._meta.label_lower] = new
                _hand_over(model, new, user, owner)
        count = sum(len(v) for v in rows.values())
        if count > MAX_ROWS:
            raise SampleRefused(module)
        # Der Verlauf der Beispiele: neu seit dem Start und an einer der angelegten Zeilen - nie fremde Eintraege.
        ids = {pk for keys in rows.values() for pk in keys}
        rows[history._meta.label_lower] = [str(pk) for pk, row in _manager(history).filter(pk__gt=history_before)
                                           .values_list("pk", "row_id") if row in ids]
    return {"rows": rows, "result": result if isinstance(result, dict) else {}, "count": count}


class SamplesInUse(Exception):
    """An den Beispieldaten haengen echte Daten (etwa ein echtes Ticket an einem Beispielkunden) - nichts geloescht."""

    def __init__(self, count: int):
        super().__init__(count)
        self.count = count


def _querysets(rows: dict):
    history = _history_model()._meta.label_lower
    for label, keys in reversed(list((rows or {}).items())):
        if label == history:
            continue
        try:
            model = apps.get_model(label)
        except (LookupError, ValueError):
            continue
        yield _manager(model).filter(pk__in=list(keys))


def in_use(rows: dict) -> int:
    """
    Wie viele andere Zeilen das Loeschen mitnaehme (Kaskade der Datenbank) - Zeilen, die nicht zu den Beispielen
    gehoeren, etwa ein echtes Ticket an einem Beispielkunden. 0: entfernen nimmt nur die Beispiele.
    """
    from django.db import router
    from django.db.models.deletion import Collector, ProtectedError, RestrictedError

    mine = {(label, str(pk)) for label, keys in (rows or {}).items() for pk in keys}
    others = 0
    for queryset in _querysets(rows):
        collector = Collector(using=router.db_for_write(queryset.model))
        try:
            collector.collect(queryset)
        except (ProtectedError, RestrictedError) as error:
            # Geschuetzt (`PROTECT`): etwas Echtes verweist darauf - es zaehlt, was es verhindert.
            others += len(getattr(error, "protected_objects", None) or getattr(error, "restricted_objects", ()))
            continue
        for model, instances in collector.data.items():
            others += sum(1 for i in instances if (model._meta.label_lower, str(i.pk)) not in mine)
        for fast in collector.fast_deletes:
            others += sum(1 for pk in fast.values_list("pk", flat=True)
                          if (fast.model._meta.label_lower, str(pk)) not in mine)
    return others


def remove(rows: dict) -> int:
    """
    Genau die aufgezeichneten Zeilen loeschen, endgueltig (nicht in den Papierkorb), rueckwaerts in der Reihenfolge
    des Anlegens. Was es nicht mehr gibt, uebergeht es. Naehme die Kaskade andere Zeilen mit, nichts
    (`SamplesInUse`). Gibt die Zahl der geloeschten Zeilen zurueck.
    """
    from core.backend.database.trash import deleting_for_real

    from .events import muted

    gone = 0
    history = _history_model()._meta.label_lower
    with muted(), deleting_for_real(), transaction.atomic():
        others = in_use(rows)
        if others:
            raise SamplesInUse(others)
        for queryset in _querysets(rows):
            gone += queryset.delete()[0]
        if rows and history in rows:
            _manager(_history_model()).filter(pk__in=list(rows[history])).delete()
    return gone


def refused_text() -> str:
    return tr("Für dieses Modul gibt es keine Beispieldaten im Betrieb.")
