"""
Zusatzfelder (Core 1.3.4) - eigene Felder an Tabellen, die ein Modul freigibt.

Ein Modul meldet eine Tabelle mit `Table(..., customizable=True)`; ein Admin legt daran Felder an
(`platform/custom_fields_api.py`). Hier steht alles, was fuer **jeden Weg** gleich gelten muss:
`/api/db`, MCP, Sicherung und Anpassungspaket rufen dieselben Funktionen - pruefen, lesen,
filtern, sortieren, schreiben.

**Wo die Werte stehen - Werte-Tabelle statt JSON-Feld.** Je Wert eine Zeile in
`CustomFieldValue` (Feld, Zeile, je Art eine getypte Spalte). Ein JSON-Feld `custom` an jeder
Zieltabelle braeuchte eine Migration in jedem Modul, das Felder anbietet, und Zahlen und Daten
in JSON vergleicht jede Datenbank anders. Die Werte-Tabelle liegt im Core, kennt kein Modul,
braucht kein `ALTER TABLE` zur Laufzeit, und Zahl, Datum, Ja/Nein filtert und sortiert die
Datenbank in ihrer eigenen Spalte. Gefiltert wird ueber `EXISTS`, sortiert ueber eine
Unterabfrage - beides vom ORM gebaut, der Feldname der Anfrage ist nur ein Wert darin, nie SQL.

**Rechte = Rechte der Tabelle.** Wer die Tabelle lesen darf, liest ihre Zusatzfelder; wer sie
schreiben darf, schreibt sie. Eigene Rechte gibt es nicht - ein zweites Rechtesystem waere eins
zu viel.

**Pflicht - auf welchen Wegen.** Ein Pflichtfeld gilt auf den Wegen **des Teams**: der Oberflaeche
(sie schreibt ueber `/api/db`), `/api/db` selbst, MCP (`custom_fields_set` und die Werkzeuge der
Module mit ihrem Parameter `custom` - `custom_fields_mcp.checked`) und eigenen Endpunkten der Module,
die fuer das Team Zeilen anlegen (etwa „Person mit Firma“ im CRM). Wer dort eine Zeile anlegt, kennt
die Felder und kann sie fuellen. **Nicht** auf den Wegen **von aussen**: Kundenportal, Formulare
der Webseite, Abgleiche mit anderen Systemen (NocoDB, Nextcloud Deck, Helpdesk), Uebernahmen und
das Einspielen einer Sicherung. Diese Wege kennen die Felder eines Kunden nicht und koennen sie
nicht fuellen; erzwaenge der Core die Pflicht dort, brache jeder Abgleich und jedes Formular ab,
sobald ein Admin ein Pflichtfeld anlegt. Sie schreiben deshalb ohne `clean` - die Zeile entsteht
ohne Wert, das Team traegt ihn nach (die Karte „Weitere Angaben“ zeigt die Luecke). Werte, die
solch ein Weg doch mitbringt (Sicherung), prueft er mit `clean(…, creating=False)`: Art und Grenzen
gelten immer, nur die Pflicht nicht.

**Regeln ohne Code** (Stufe 3, `custom_rules.py`): je Feld „Pflicht wenn“, „sichtbar wenn“ und ein
berechneter Wert, je Tabelle Pruefungen beim Speichern. Sie brauchen die ganze Zeile (eingebaute
Spalten aus `Table.rule_columns` und alle Zusatzfelder) und laufen darum **nach** dem Speichern der
Zeile, in derselben Transaktion (`apply_rules`): scheitert eine, rollt alles zurueck. `clean` gibt
dafuer `Checked` zurueck - die Werte samt Tabelle und Weg; `write` wendet danach die Regeln an. Die
Pflicht (auch „Pflicht wenn“) und die Pruefungen gelten wie bisher nur auf den Wegen des Teams, ein
verstecktes Feld („sichtbar wenn“ trifft nicht zu) ist nie Pflicht. **Berechnete Werte** rechnet der
Server bei jedem Speichern neu, auf jedem Weg (auch Abgleich und Sicherung, `on_row_saved`); was ein
Weg fuer sie mitschickt, faellt weg.

**Felder ruhen.** Meldet ein Modul eine Tabelle nicht mehr als anpassbar (Modul aus, entfernt oder
`customizable` gestrichen), bleiben Felder und Werte in der Datenbank, werden aber nirgends gezeigt
oder geprueft (`resting_fields`). Unter Einstellungen → Zusatzfelder steht der Hinweis, ein Admin
kann sie dort loeschen; kommt das Modul zurueck, sind sie wieder da.
"""

from __future__ import annotations

import math
import re
from datetime import date

from django.db.models import Exists, F, OuterRef, Q, Subquery
from django.db.models.signals import post_delete, post_save

from core.backend.database import custom_rules
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

#: Technischer Name: `x_` und danach Kleinbuchstaben, Ziffern, `_` - kein `__` (Djangos Trenner).
NAME = re.compile(r"^x_[a-z0-9](?:[a-z0-9]|_(?!_)){0,37}\Z")
#: Wert einer Auswahl: kurz, ohne Leer- und Sonderzeichen - er steht in Adressen und Dateien.
OPTION = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}\Z")
#: Ein Datum, wahlweise mit Uhrzeit dahinter (die faellt weg).
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ][0-9:.+\-Z]{0,25})?$")

KINDS = ("text", "longtext", "number", "date", "choice", "boolean", "reference")
TEXT_KINDS = ("text", "longtext", "choice", "reference")

#: Grenzen - dieselben prueft das Anpassungspaket im Browser (`customFields.ts`).
LIMITS = {
    "fields_per_table": 50,
    "label": 80,
    "choices": 100,
    "choice_label": 80,
    "text": 1000,
    "longtext": 10000,
    "number": 1e15,
}
DEFAULT_TEXT_LENGTH = 255


def column_of(kind: str) -> str:
    """Die Spalte in `CustomFieldValue`, in der eine Art steht."""
    return {"number": "value_num", "date": "value_date", "boolean": "value_bool"}.get(kind, "value_text")


# --- Tabellen ------------------------------------------------------------------------------


def tables():
    """Eine Kopie der angemeldeten Tabellen - eigene Tabellen aendern sie zur Laufzeit."""
    from core.backend import registry

    return registry.all_tables()


def customizable(name: str):
    """Die `Table` zu einem Namen, wenn sie Zusatzfelder erlaubt - sonst `None`."""
    table = tables().get(name)
    return table if table is not None and getattr(table, "customizable", False) else None


def customizable_names() -> list[str]:
    return [name for name, table in tables().items() if getattr(table, "customizable", False)]


def readable(name: str, user) -> bool:
    """
    Darf dieses Konto die Tabelle lesen? Dieselbe Pruefung wie die Tuer vor `/api/db`
    (`module_gate.py`: Modul an, fuer die Gruppen frei) und `hidden_columns` (`read_right`).
    """
    from ninja.errors import HttpError

    from core.backend import registry
    from core.backend.database.db_api import hidden_columns
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    table = tables().get(name)
    if table is None:
        return False
    owner = registry.TABLE_OWNERS.get(name) or "core"
    if owner != "core" and (not is_enabled(owner) or not is_allowed(user, owner)):
        return False
    try:
        hidden_columns(table, user)
    except HttpError:
        return False
    return True


def writable(name: str, user) -> bool:
    """Darf dieses Konto in die Tabelle schreiben? Lesen und dazu `Table.access` (eigene Tabellen)."""
    from core.backend.database.db_api import access_level

    table = tables().get(name)
    return table is not None and not table.read_only and readable(name, user) \
        and access_level(table, user) == "write"


def matches_fixed(table, row) -> bool:
    """Gehoert die Zeile zu dieser Tabelle? Mehrere Namen teilen ein Modell (`Table.fixed`)."""
    return all(getattr(row, key, None) == value for key, value in (table.fixed or {}).items())


def after_values(name: str, row) -> None:
    """`Table.on_values` - nach dem Schreiben der Werte und Regeln (Titel einer eigenen Tabelle)."""
    table = tables().get(name)
    hook = getattr(table, "on_values", None) if table is not None else None
    if hook is not None:
        hook(row)


def fields_for(name: str):
    """Die Felder einer Tabelle, in ihrer Reihenfolge."""
    from core.backend.platform.models import CustomField

    if customizable(name) is None:
        return []
    return list(CustomField.objects.filter(table=name).order_by("position", "name"))


# --- Lesen -----------------------------------------------------------------------------------


def to_json(field, value):
    if value is None:
        return None
    if field.kind == "date":
        return value.isoformat()
    if field.kind == "number":
        return int(value) if float(value).is_integer() and abs(value) < 2**53 else value
    return value


def values_for(name: str, ids, fields=None) -> dict:
    """`{row_id (str): {x_name: wert}}` - eine Abfrage fuer alle Zeilen."""
    from core.backend.platform.models import CustomFieldValue

    fields = fields if fields is not None else fields_for(name)
    if not fields or not ids:
        return {}
    by_id = {f.id: f for f in fields}
    out: dict = {}
    rows = CustomFieldValue.objects.filter(field_id__in=by_id, row_id__in=list(ids))
    for value in rows.iterator(chunk_size=500):
        field = by_id[value.field_id]
        out.setdefault(str(value.row_id), {})[field.name] = to_json(field, getattr(value, column_of(field.kind)))
    return out


def attach(name: str, rows: list[dict], fields=None) -> list[dict]:
    """Jede Zeile bekommt alle Zusatzfelder als Spalten `x_…` - leer als `None`."""
    fields = fields if fields is not None else fields_for(name)
    if not fields:
        return rows
    found = values_for(name, [row["id"] for row in rows if row.get("id")], fields)
    for row in rows:
        mine = found.get(str(row.get("id")), {})
        for field in fields:
            row[field.name] = mine.get(field.name)
    return rows


# --- Filtern, suchen, sortieren ----------------------------------------------------------------


def field_named(name: str, column: str, fields=None):
    """Das Feld zu `x_…` an dieser Tabelle - oder ein 400, nie ein stilles Nichts."""
    from ninja.errors import HttpError

    if not NAME.match(column):
        raise HttpError(400, tr("Unbekannte Spalte {key}", key=repr(column)))
    for field in fields if fields is not None else fields_for(name):
        if field.name == column:
            return field
    raise HttpError(400, tr("Unbekannte Spalte {key}", key=repr(column)))


def filter_value(field, raw: str):
    """Ein Wert aus der Adresse in der Art des Felds - sonst 400."""
    from ninja.errors import HttpError

    try:
        if field.kind == "number":
            number = float(raw)
            if not math.isfinite(number):
                raise ValueError
            return number
        if field.kind == "date":
            # `lte` der Datentabelle schickt das Ende des Tages (`2026-10-26T23:59:59.999`).
            return date.fromisoformat(raw[:10])
        if field.kind == "boolean":
            if raw not in ("true", "false"):
                raise ValueError
            return raw == "true"
    except ValueError:
        raise HttpError(400, tr("{value} passt nicht zum Feld {field}.", value=repr(raw), field=field.name))
    return raw


def _values(field, **lookups):
    from core.backend.platform.models import CustomFieldValue

    return CustomFieldValue.objects.filter(field=field, row_id=OuterRef("pk"), **lookups)


def apply_filter(queryset, field, raw: str):
    """`x_feld=eq.…` wie bei jeder Spalte (`db_api.apply_filter`) - als `EXISTS` auf die Werte."""
    from ninja.errors import HttpError

    column = column_of(field.kind)
    operator, _, value = raw.partition(".")
    present = {f"{column}__isnull": False}
    if operator in ("eq", "neq") and value in ("null", ""):
        has = Exists(_values(field, **present))
        return queryset.filter(~has if operator == "eq" else has)
    if operator in ("eq", "neq"):
        match = Exists(_values(field, **{column: filter_value(field, value)}))
        return queryset.filter(match if operator == "eq" else ~match)
    if operator == "in":
        items = [filter_value(field, item) for item in value.strip("()").split(",") if item]
        return queryset.filter(Exists(_values(field, **{f"{column}__in": items})))
    if operator in ("gt", "gte", "lt", "lte"):
        if value in ("", "null"):
            raise HttpError(400, tr("{operator} braucht einen Wert", operator=repr(operator)))
        return queryset.filter(Exists(_values(field, **{f"{column}__{operator}": filter_value(field, value)})))
    if operator == "ilike":
        if field.kind not in ("text", "longtext"):
            raise HttpError(400, tr("{operator} geht nur bei Text.", operator=repr(operator)))
        if value in ("", "null"):
            raise HttpError(400, tr("{operator} braucht einen Wert", operator=repr(operator)))
        return queryset.filter(Exists(_values(field, value_text__icontains=value)))
    raise HttpError(400, tr("Unbekannter Operator {operator}", operator=repr(operator)))


def search_condition(name: str, text: str):
    """`q=`: auch in den Text-Zusatzfeldern - eine Bedingung zum ODER der Suchspalten."""
    from core.backend.platform.models import CustomFieldValue

    fields = [f for f in fields_for(name) if f.kind in ("text", "longtext")]
    if not fields:
        return None
    return Q(Exists(CustomFieldValue.objects.filter(field__in=fields, row_id=OuterRef("pk"),
                                                    value_text__icontains=text)))


def apply_order(queryset, field, descending: bool):
    """Sortieren nach `x_…` - leer immer am Ende, wie bei JSON-Feldern."""
    value = Subquery(_values(field).values(column_of(field.kind))[:1])
    queryset = queryset.annotate(_custom_order=value)
    expression = F("_custom_order")
    return queryset.order_by(expression.desc(nulls_last=True) if descending else expression.asc(nulls_last=True))


# --- Pruefen ---------------------------------------------------------------------------------


def split(row: dict) -> tuple[dict, dict]:
    """Die Zeile ohne und die Zusatzfelder (`x_…`) allein."""
    plain = {k: v for k, v in row.items() if not str(k).startswith("x_")}
    custom = {k: v for k, v in row.items() if str(k).startswith("x_")}
    return plain, custom


def _empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def label_of(field) -> str:
    from django.utils import translation

    if (translation.get_language() or "de").startswith("en") and field.label_en:
        return field.label_en
    return field.label_de


def clean_value(field, value, user):
    """
    Ein Wert in der Art des Felds - oder `DataRuleError` mit einem Satz fuer Menschen.

    `None` heisst leer (der Wert wird geloescht). Ein Verweis darf nur auf eine Zeile zeigen,
    die das Konto selbst sehen darf - sonst liesse sich ueber den Verweis erraten, ob es eine
    fremde Kennung gibt.
    """
    label = label_of(field)
    if _empty(value):
        return None
    options = field.options or {}
    kind = field.kind
    if kind in ("text", "longtext"):
        if not isinstance(value, str):
            raise DataRuleError(tr("{field} muss Text sein.", field=label))
        limit = int(options.get("max_length") or (DEFAULT_TEXT_LENGTH if kind == "text" else LIMITS["longtext"]))
        if len(value) > limit:
            raise DataRuleError(tr("{field} ist zu lang (höchstens {max} Zeichen).", field=label, max=limit))
        return value
    if kind == "number":
        if isinstance(value, bool):
            raise DataRuleError(tr("{field} muss eine Zahl sein.", field=label))
        try:
            number = float(value.replace(",", ".")) if isinstance(value, str) else float(value)
        except (TypeError, ValueError, OverflowError):  # Overflow: Ganzzahl jenseits von float
            raise DataRuleError(tr("{field} muss eine Zahl sein.", field=label))
        if not math.isfinite(number) or abs(number) > LIMITS["number"]:
            raise DataRuleError(tr("{field} muss eine Zahl sein.", field=label))
        low, high = options.get("min"), options.get("max")
        if low is not None and number < low:
            raise DataRuleError(tr("{field} muss mindestens {min} sein.", field=label, min=low))
        if high is not None and number > high:
            raise DataRuleError(tr("{field} darf höchstens {max} sein.", field=label, max=high))
        return number
    if kind == "date":
        if not isinstance(value, str) or not DATE.match(value):
            raise DataRuleError(tr("{field} muss ein Datum sein (JJJJ-MM-TT).", field=label))
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            raise DataRuleError(tr("{field} muss ein Datum sein (JJJJ-MM-TT).", field=label))
    if kind == "boolean":
        if not isinstance(value, bool):
            raise DataRuleError(tr("{field} muss ja oder nein sein.", field=label))
        return value
    if kind == "choice":
        allowed = [c.get("value") for c in options.get("choices") or []]
        if value not in allowed:
            raise DataRuleError(tr("{field}: {value} ist keine der Auswahlen.", field=label, value=repr(value)))
        return value
    if kind == "reference":
        return check_reference(field, value, user, label)
    raise DataRuleError(tr("{field} hat eine unbekannte Art.", field=label))


def check_reference(field, value, user, label: str) -> str:
    import uuid

    from core.backend.database.db_api import base_queryset

    target = (field.options or {}).get("target")
    table = customizable(target) if target else None
    try:
        pk = uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise DataRuleError(tr("{field} zeigt auf keinen Datensatz.", field=label))
    if table is None or user is None or not readable(target, user) \
            or not base_queryset(table, user).filter(pk=pk).exists():
        raise DataRuleError(tr("{field} zeigt auf keinen Datensatz.", field=label))
    return str(pk)


class Checked(dict):
    """
    Gepruefte Werte (`clean`) - `{feld: wert}` und dazu, fuer welche Tabelle, ob angelegt wird und
    ob der Weg einer des Teams ist. `write` wendet damit nach dem Speichern die Regeln an.
    """

    def __init__(self, *args, table: str = "", creating: bool = False, team: bool = True):
        super().__init__(*args)
        self.table, self.creating, self.team = table, creating, team


def has_conditions(field) -> bool:
    rules = field.rules or {}
    return bool(rules.get("visible_if") or rules.get("required_if"))


def is_computed(field) -> bool:
    return bool((field.rules or {}).get("formula"))


def clean(name: str, custom: dict, user, *, creating: bool, fields=None, team: bool = True) -> Checked:
    """
    Die Zusatzfelder einer Zeile pruefen - `{feld: wert oder None}`.

    Unbekannte Felder sind ein Fehler, keine Stille: ein Tippfehler im Namen schriebe sonst
    nichts und meldete Erfolg. Pflicht gilt beim Anlegen fuer jedes Pflichtfeld, beim Aendern
    fuer jedes, das die Anfrage leeren will. Ein Feld mit Bedingung („sichtbar wenn“, „Pflicht
    wenn“) prueft `apply_rules` nach dem Speichern - dafuer braucht es die ganze Zeile. Werte fuer
    berechnete Felder fallen weg: die rechnet der Server. `team=False`: ein Weg von aussen
    (Sicherung) - Art und Grenzen gelten, Pflicht und Pruefungen nicht.
    """
    fields = fields if fields is not None else fields_for(name)
    by_name = {f.name: f for f in fields}
    unknown = sorted(key for key in custom if key not in by_name)
    if unknown:
        raise DataRuleError(tr("Unbekanntes Zusatzfeld: {names}.", names=", ".join(unknown)))
    cleaned = Checked(table=name, creating=creating, team=team)
    for key, value in custom.items():
        field = by_name[key]
        if is_computed(field):
            continue
        cleaned[field] = clean_value(field, value, user)
    if not team:
        return cleaned
    for field in fields:
        if not field.required or has_conditions(field) or is_computed(field):
            continue
        if (creating and cleaned.get(field) is None) or (field in cleaned and cleaned[field] is None):
            raise DataRuleError(tr("{field} ist ein Pflichtfeld.", field=label_of(field)))
    return cleaned


# --- Regeln ohne Code ----------------------------------------------------------------------------


def column_kind(model_field) -> str:
    """Die Art einer eingebauten Spalte fuer Regeln - aus dem Modellfeld."""
    from django.db import models

    if getattr(model_field, "choices", None):
        return "choice"
    if isinstance(model_field, models.BooleanField):
        return "boolean"
    if isinstance(model_field, (models.IntegerField, models.FloatField, models.DecimalField)):
        return "number"
    if isinstance(model_field, models.DateField):  # auch DateTimeField
        return "date"
    return "text"


def rule_columns(name: str) -> list[dict]:
    """Die eingebauten Spalten, die das Modul fuer Regeln freigibt (`Table.rule_columns`)."""
    from django.core.exceptions import FieldDoesNotExist

    table = customizable(name)
    if table is None:
        return []
    out = []
    for column, spec in (table.rule_columns or {}).items():
        spec = {"label": spec} if isinstance(spec, str) else dict(spec or {})
        try:
            model_field = table.model._meta.get_field(column)
        except FieldDoesNotExist:
            continue
        kind = column_kind(model_field)
        entry = {"name": column, "label": spec.get("label") or column, "kind": kind}
        if kind == "choice":
            labels = spec.get("choices") or {}
            entry["choices"] = [{"value": str(value), "label": labels.get(str(value), "")}
                                for value, _ in model_field.flatchoices]
        out.append(entry)
    return out


class Rules:
    """Alles, was die Regeln einer Tabelle brauchen - einmal geladen, fuer viele Zeilen."""

    def __init__(self, name: str, fields=None):
        from core.backend.platform.models import CustomCheck

        self.name = name
        self.fields = fields if fields is not None else fields_for(name)
        self.columns = rule_columns(name)
        self.checks = list(CustomCheck.objects.filter(table=name).order_by("position")) \
            if customizable(name) is not None else []
        self.types = {c["name"]: custom_rules.TYPE_OF_KIND[c["kind"]] for c in self.columns}
        self.types.update({f.name: custom_rules.TYPE_OF_KIND[f.kind] for f in self.fields})
        self.computed = [f for f in self.fields if is_computed(f)]
        self.active = bool(self.checks or self.computed or any(has_conditions(f) for f in self.fields))

    def formula_types(self) -> dict:
        """Was ein Ausdruck lesen darf: alles ausser berechneten Feldern (keine Ketten, keine Kreise)."""
        computed = {f.name for f in self.computed}
        return {k: v for k, v in self.types.items() if k not in computed}


def column_value(row, column: str):
    """Der Wert einer eingebauten Spalte in der Form der Regeln - Datum als `JJJJ-MM-TT`."""
    from datetime import datetime
    from decimal import Decimal

    from django.utils import timezone

    value = getattr(row, column, None)
    if isinstance(value, datetime):
        value = (timezone.localtime(value) if timezone.is_aware(value) else value).date()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def record_of(rules: Rules, row) -> dict:
    """Die Zeile, wie Regeln sie sehen: freigegebene Spalten und alle Zusatzfelder."""
    record = {c["name"]: column_value(row, c["name"]) for c in rules.columns}
    stored_values = values_for(rules.name, [row.pk], rules.fields).get(str(row.pk), {})
    record.update({f.name: stored_values.get(f.name) for f in rules.fields})
    return record


def computed_value(field, value):
    """Ein berechneter Wert in der Art des Felds - zu langer Text wird gekuerzt, Unpassendes leer."""
    if value is None:
        return None
    if field.kind == "number":
        return value if isinstance(value, float) else None
    if field.kind == "date":
        return date.fromisoformat(value) if isinstance(value, str) else None
    if not isinstance(value, str):
        return None
    limit = int((field.options or {}).get("max_length")
                or (DEFAULT_TEXT_LENGTH if field.kind == "text" else LIMITS["longtext"]))
    return value[:limit] or None


def compute(rules: Rules, row, record: dict) -> dict:
    """Die berechneten Felder neu rechnen und speichern - `record` bekommt die neuen Werte."""
    if not rules.computed:
        return record
    types = rules.formula_types()
    changes = {}
    for field in rules.computed:
        value = computed_value(field, custom_rules.formula_value(field.rules["formula"], types, record))
        shown = to_json(field, value)
        if shown != record.get(field.name):
            changes[field] = value
        record[field.name] = shown
    if changes:
        write_values(row.pk, changes)
    return record


def enforce(rules: Rules, record: dict, touched: dict, *, creating: bool) -> None:
    """
    Pflicht mit Bedingung und Pruefungen - nur auf den Wegen des Teams. Ein Feld, dessen „sichtbar
    wenn“ nicht zutrifft, ist nie Pflicht. „Pflicht wenn“ gilt bei jedem Speichern, solange die
    Bedingung zutrifft; „Pflicht“ ohne Bedingung wie bisher beim Anlegen und beim Leeren.
    """
    matches = custom_rules.matches
    for field in rules.fields:
        conditions = field.rules or {}
        if is_computed(field) or not has_conditions(field) or field.kind == "boolean":
            continue
        if conditions.get("visible_if") and not matches(conditions["visible_if"], record, rules.types):
            continue
        needed = bool(conditions.get("required_if")) and matches(conditions["required_if"], record, rules.types)
        if not needed and field.required:
            needed = creating or (field in touched and touched[field] is None)
        if needed and custom_rules.empty(record.get(field.name)):
            raise DataRuleError(tr("{field} ist ein Pflichtfeld.", field=label_of(field)))
    for check in rules.checks:
        if matches(check.condition, record, rules.types):
            raise DataRuleError(check_message(check))


def check_message(check) -> str:
    from django.utils import translation

    if (translation.get_language() or "de").startswith("en") and check.message_en:
        return check.message_en
    return check.message_de


def apply_rules(name: str, row, touched: dict, *, creating: bool, team: bool = True, rules: Rules | None = None):
    """Nach dem Speichern einer Zeile: berechnete Felder neu, dann (Team) Pflicht und Pruefungen."""
    rules = rules if rules is not None else Rules(name)
    if not rules.active:
        return
    record = compute(rules, row, record_of(rules, row))
    if team:
        enforce(rules, record, touched, creating=creating)


def finish(name: str, row, cleaned: dict, *, creating: bool, rules: Rules | None = None) -> None:
    """Fuer `/api/db`: die geprueften Werte schreiben und die Regeln anwenden - nach dem Speichern."""
    write_values(row.pk, cleaned)
    team = cleaned.team if isinstance(cleaned, Checked) else True
    apply_rules(name, row, cleaned, creating=creating, team=team, rules=rules)
    after_values(name, row)


def on_row_saved(sender, instance, raw=False, **kwargs) -> None:
    """Jede gespeicherte Zeile einer anpassbaren Tabelle rechnet ihre berechneten Felder neu - jeder Weg."""
    from core.backend.platform.models import CustomField

    if raw or instance.pk is None:
        return
    for name, table in list(tables().items()):
        if not getattr(table, "customizable", False) or table.model is not sender or not matches_fixed(table, instance):
            continue
        if not CustomField.objects.filter(table=name, rules__has_key="formula").exists():
            continue
        rules = Rules(name)
        if rules.computed:
            compute(rules, instance, record_of(rules, instance))


def recompute_all(name: str) -> int:
    """Nach einer neuen oder geaenderten Formel: alle Zeilen der Tabelle neu rechnen."""
    table = customizable(name)
    if table is None:
        return 0
    rules = Rules(name)
    if not rules.computed:
        return 0
    count = 0
    rows = table.model.objects.filter(**table.fixed) if table.fixed else table.model.objects.all()
    for row in rows.iterator(chunk_size=500):
        compute(rules, row, record_of(rules, row))
        count += 1
    return count


# --- Schreiben ---------------------------------------------------------------------------------


def write_values(row_pk, cleaned: dict) -> None:
    """Werte an eine Zeile schreiben; `None` loescht den Wert. Ohne Regeln."""
    from core.backend.database import history
    from core.backend.platform.models import CustomFieldValue

    # Verlauf je Feld (Core 1.3.8): der alte Stand, bevor er ueberschrieben wird.
    before = history.custom_before(row_pk, cleaned)
    for field, value in cleaned.items():
        if value is None:
            CustomFieldValue.objects.filter(field=field, row_id=row_pk).delete()
            continue
        defaults = {"value_text": None, "value_num": None, "value_date": None, "value_bool": None}
        defaults[column_of(field.kind)] = value
        CustomFieldValue.objects.update_or_create(field=field, row_id=row_pk, defaults=defaults)
    history.custom_changes(row_pk, cleaned, before)


def write(row_pk, cleaned: dict) -> None:
    """
    Die geprueften Werte an eine Zeile schreiben und danach die Regeln anwenden (`apply_rules`) -
    auch, wenn `cleaned` leer ist: eine geaenderte Spalte kann eine Bedingung treffen. Wer schreibt,
    tut es in einer Transaktion (`/api/db`, MCP, die Endpunkte der Module): scheitert eine Regel,
    entsteht die Zeile nicht.
    """
    write_values(row_pk, cleaned)
    name = cleaned.table if isinstance(cleaned, Checked) else (next(iter(cleaned)).table if cleaned else "")
    table = customizable(name) if name else None
    row = table.model.objects.filter(pk=row_pk).first() if table is not None else None
    if row is None:
        return
    if isinstance(cleaned, Checked):
        apply_rules(name, row, cleaned, creating=cleaned.creating, team=cleaned.team)
    else:
        apply_rules(name, row, cleaned, creating=False, team=False)
    after_values(name, row)


def set_values(name: str, row, custom: dict, user, *, creating: bool = False) -> dict:
    """Pruefen und schreiben in einem - fuer MCP und andere Wege mit einer Zeile in der Hand."""
    fields = fields_for(name)
    cleaned = clean(name, custom, user, creating=creating, fields=fields)
    write(row.pk, cleaned)
    return values_for(name, [row.pk], fields).get(str(row.pk), {})


def prepare(name: str, custom, user, *, creating: bool) -> dict:
    """
    Fuer eigene Wege eines Moduls, die fuer das Team eine Zeile anlegen oder aendern (ein Endpunkt,
    ein MCP-Werkzeug): **vor** dem Speichern pruefen, danach `write(row.pk, cleaned)`. So entsteht
    keine Zeile, deren Pflichtfeld fehlt. `custom` ist `{x_…: wert}` oder leer; beim Anlegen
    (`creating=True`) gilt jedes Pflichtfeld, auch wenn `custom` es nicht nennt. Ist die Tabelle
    (noch) nicht anpassbar, gibt es nichts zu pruefen - ein Wert dafuer ist dann ein Fehler.
    """
    if custom in (None, ""):
        custom = {}
    if not isinstance(custom, dict):
        raise DataRuleError(tr("custom muss ein Objekt mit Feldern x_… sein."))
    if customizable(name) is None:
        if custom:
            raise DataRuleError(tr("Unbekanntes Zusatzfeld: {names}.", names=", ".join(sorted(map(str, custom)))))
        return {}
    return clean(name, custom, user, creating=creating)


def stored(name: str, row_pk) -> dict:
    """Die Werte einer Zeile, `{x_…: wert}` mit allen Feldern (leer als `None`) - fuer Antworten."""
    fields = fields_for(name)
    found = values_for(name, [row_pk], fields).get(str(row_pk), {})
    return {f.name: found.get(f.name) for f in fields}


# --- Rueckverweise ---------------------------------------------------------------------------

#: Hoechstens so viele Zeilen je Feld - dazu die Zahl aller, die das Konto sieht.
BACKLINK_LIMIT = 20


def backlinks(name: str, row_id, user, *, limit: int = BACKLINK_LIMIT) -> list[dict]:
    """
    Wer zeigt hierher? Je Verweis-Zusatzfeld mit Ziel `name` die Zeilen, deren Wert `row_id` ist.

    Nur Tabellen, die das Konto lesen darf (`readable` - dieselbe Tuer wie vor `/api/db`), und nur
    Zeilen, die es dort saehe (`base_queryset`: Eigentum, `Table.access`, `fixed`). Der Name einer
    Zeile kommt aus ihren benennenden Spalten (`label_columns`), ohne Spalten, die das Konto nicht
    sehen darf (`read_rights`). Je Feld: `{"table", "label", "custom", "row_href", "field",
    "total", "rows": [{"id", "label", "display_id"}]}` - hoechstens `limit` Zeilen, neueste zuerst.
    Ob das Konto die Zeile `row_id` selbst sehen darf, prueft der Aufrufer.
    """
    from core.backend.database import custom_tables
    from core.backend.database.db_api import base_queryset, hidden_columns, serialize, visible
    from core.backend.platform.models import CustomField, CustomFieldValue

    target = str(row_id)
    fields = [field for field in CustomField.objects.filter(kind="reference").order_by("table", "position", "name")
              if (field.options or {}).get("target") == name]
    out: list[dict] = []
    for field in fields:
        source = customizable(field.table)
        if source is None or not readable(field.table, user):
            continue
        pointing = CustomFieldValue.objects.filter(field=field, value_text=target).values("row_id")
        queryset = base_queryset(source, user).filter(pk__in=pointing)
        total = queryset.count()
        if not total:
            continue
        model_fields = {f.name for f in source.model._meta.get_fields()}
        order = ("-created_at", "-pk") if "created_at" in model_fields else ("-pk",)
        rows = [serialize(row, source) for row in queryset.order_by(*order)[:limit]]
        if any(str(column).startswith("x_") for column in source.label_columns):
            rows = attach(field.table, rows)
        hidden = hidden_columns(source, user)
        custom = custom_tables.is_custom(field.table)
        out.append({
            "table": field.table,
            "label": (custom_tables.localized(field.table) or source.label) if custom else source.label,
            "custom": custom,
            "row_href": source.row_href,
            "field": {"name": field.name, "label_de": field.label_de, "label_en": field.label_en},
            "total": total,
            "rows": [backlink_row(visible(row, hidden), source.label_columns) for row in rows],
        })
    return out


def backlink_row(row: dict, columns) -> dict:
    """Kennung, Name und Nummer einer Zeile - wie `recordLabel` im Browser."""
    parts = [str(row.get(column) or "").strip() for column in columns]
    display_id = str(row.get("display_id") or "")
    label = " ".join(part for part in parts if part) or display_id or str(row.get("id") or "")
    return {"id": str(row.get("id") or ""), "label": label, "display_id": display_id}


# --- Ruhende Felder ----------------------------------------------------------------------------


def resting_fields() -> list[dict]:
    """
    Felder an Tabellen, die gerade niemand als anpassbar meldet - **sie ruhen** (Core 1.3.4,
    Pruefung beim Update, Stufe 1). Grund: `removed` (keine anpassbare Tabelle dieses Namens mehr -
    Modul entfernt oder `customizable` gestrichen) oder `disabled` (das Modul ist aus).
    Je Tabelle: `{"table", "module", "reason", "fields": [describe… + "values"], "values": n}`.
    """
    from django.db.models import Count

    from core.backend import registry
    from core.backend.platform.models import CustomField
    from core.backend.registry.state import is_enabled

    active = set(customizable_names())
    out: dict[str, dict] = {}
    rows = CustomField.objects.annotate(count=Count("values")).order_by("table", "position", "name")
    for field in rows:
        owner = registry.TABLE_OWNERS.get(field.table) or ""
        if field.table not in active:
            reason = "removed"
        elif owner and owner != "core" and not is_enabled(owner):
            reason = "disabled"
        else:
            continue
        entry = out.setdefault(field.table, {"table": field.table, "module": owner, "reason": reason,
                                             "fields": [], "values": 0})
        entry["fields"].append({**describe(field), "values": field.count})
        entry["values"] += field.count
    return list(out.values())


# --- Loeschen ----------------------------------------------------------------------------------


def on_row_deleted(sender, instance, **kwargs) -> None:
    """Geht eine Zeile einer anpassbaren Tabelle, gehen ihre Werte mit."""
    from core.backend.platform.models import CustomFieldValue

    names = [name for name, table in list(tables().items())
             if getattr(table, "customizable", False) and table.model is sender]
    if names and instance.pk is not None:
        CustomFieldValue.objects.filter(field__table__in=names, row_id=instance.pk).delete()


def watch_deletes(model) -> None:
    """An Loeschen und Speichern dieses Modells haengen - einmal je Modell (`register_table`)."""
    post_delete.connect(on_row_deleted, sender=model, dispatch_uid=f"custom_fields_{model._meta.label_lower}",
                        weak=False)
    post_save.connect(on_row_saved, sender=model, dispatch_uid=f"custom_fields_saved_{model._meta.label_lower}",
                      weak=False)


# --- Definitionen ------------------------------------------------------------------------------


def _text(spec: dict, key: str, limit: int, *, required: bool = False) -> str:
    value = spec.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise DataRuleError(tr("{key} muss Text sein.", key=key))
    value = value.strip()
    if required and not value:
        raise DataRuleError(tr("{key} fehlt.", key=key))
    if len(value) > limit:
        raise DataRuleError(tr("{key} ist zu lang (höchstens {max} Zeichen).", key=key, max=limit))
    return value


def _number(value, key: str):
    if value in (None, ""):
        return None
    # `abs` zuerst: eine riesige Ganzzahl liesse `math.isfinite` mit OverflowError scheitern.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or abs(value) > LIMITS["number"] \
            or not math.isfinite(value):
        raise DataRuleError(tr("{key} muss eine Zahl sein.", key=key))
    return value


def clean_options(kind: str, raw, *, table: str) -> dict:
    """Was je Art an Einstellungen gilt - alles andere faellt weg."""
    raw = raw if isinstance(raw, dict) else {}
    if kind in ("text", "longtext"):
        ceiling = LIMITS[kind]
        length = raw.get("max_length")
        if length in (None, ""):
            return {}
        if isinstance(length, bool) or not isinstance(length, int) or not 1 <= length <= ceiling:
            raise DataRuleError(tr("max_length muss zwischen 1 und {max} liegen.", max=ceiling))
        return {"max_length": length}
    if kind == "number":
        low, high = _number(raw.get("min"), "min"), _number(raw.get("max"), "max")
        if low is not None and high is not None and low > high:
            raise DataRuleError(tr("min ist größer als max."))
        return {k: v for k, v in (("min", low), ("max", high)) if v is not None}
    if kind == "choice":
        choices = raw.get("choices")
        if not isinstance(choices, list) or not choices:
            raise DataRuleError(tr("Eine Auswahl braucht mindestens eine Möglichkeit."))
        if len(choices) > LIMITS["choices"]:
            raise DataRuleError(tr("Höchstens {max} Möglichkeiten.", max=LIMITS["choices"]))
        out, seen = [], set()
        for choice in choices:
            if not isinstance(choice, dict):
                raise DataRuleError(tr("Eine Möglichkeit braucht value und label_de."))
            value = choice.get("value")
            if not isinstance(value, str) or not OPTION.match(value) or value in seen:
                raise DataRuleError(tr("Ungültiger oder doppelter Wert einer Möglichkeit: {value}", value=repr(value)))
            seen.add(value)
            out.append({
                "value": value,
                "label_de": _text(choice, "label_de", LIMITS["choice_label"], required=True),
                "label_en": _text(choice, "label_en", LIMITS["choice_label"]),
            })
        return {"choices": out}
    if kind == "reference":
        target = raw.get("target")
        if not isinstance(target, str) or customizable(target) is None:
            raise DataRuleError(tr("Ein Verweis braucht eine Tabelle, die Zusatzfelder erlaubt."))
        return {"target": target}
    return {}


COMPUTABLE = ("number", "date", "text", "longtext")
RESULT_TYPE = {"number": "number", "date": "date", "text": "text", "longtext": "text"}


def table_kinds(table: str, siblings=None) -> dict:
    """
    Name -> `{"kind", "formula"}` aller Felder einer Tabelle, die eine Regel nennen darf: die
    gespeicherten Zusatzfelder, ueberschrieben von `siblings` (Felder desselben Pakets), und die
    freigegebenen Spalten.
    """
    from core.backend.platform.models import CustomField

    out = {c["name"]: {"kind": c["kind"], "formula": ""} for c in rule_columns(table)}
    for field in CustomField.objects.filter(table=table):
        out[field.name] = {"kind": field.kind, "formula": (field.rules or {}).get("formula") or ""}
    for spec in siblings or []:
        if isinstance(spec, dict) and spec.get("table") == table and isinstance(spec.get("name"), str) \
                and spec.get("kind") in KINDS:
            rules = spec.get("rules") if isinstance(spec.get("rules"), dict) else {}
            out[spec["name"]] = {"kind": spec["kind"], "formula": rules.get("formula") or ""}
    return out


def clean_rules(raw, *, table: str, name: str, kind: str, siblings=None) -> dict:
    """
    Die Regeln eines Felds pruefen - Bedingungen gegen die Felder der Tabelle, den Ausdruck mit dem
    Parser (`custom_rules.compile_formula`), nie mit `eval`. Ein berechnetes Feld liest keine anderen
    berechneten Felder und wird von keinem gelesen - so gibt es weder Ketten noch Kreise.
    """
    if raw in (None, ""):
        raw = {}
    if not isinstance(raw, dict):
        raise DataRuleError(tr("rules ist ein Objekt mit required_if, visible_if und formula."))
    known = table_kinds(table, siblings)
    known[name] = {"kind": kind, "formula": raw.get("formula") or ""}
    types = {key: custom_rules.TYPE_OF_KIND[entry["kind"]] for key, entry in known.items()}
    out = {}
    for key in ("visible_if", "required_if"):
        condition = custom_rules.clean_condition(raw.get(key), types, own=name)
        if condition:
            out[key] = condition
    formula = raw.get("formula")
    if formula not in (None, ""):
        if not isinstance(formula, str):
            raise DataRuleError(tr("Der Ausdruck ist Text."))
        if kind not in COMPUTABLE:
            raise DataRuleError(tr("Berechnen lassen sich Zahl, Datum und Text."))
        computed = {key for key, entry in known.items() if entry["formula"] and key != name}
        node = custom_rules.compile_formula(formula, {k: v for k, v in types.items() if k not in computed and k != name})
        if node[1] != RESULT_TYPE[kind]:
            raise DataRuleError(tr("Der Ausdruck ergibt {result}, das Feld erwartet {expected}.",
                                   result=custom_rules.type_label(node[1]),
                                   expected=custom_rules.type_label(RESULT_TYPE[kind])))
        out["formula"] = formula.strip()
        out.pop("required_if", None)
    for other, entry in known.items():
        if other == name or not entry["formula"]:
            continue
        try:
            reads = custom_rules.fields_of(custom_rules.compile_formula(entry["formula"], types))
        except custom_rules.RuleError:
            continue
        if name in reads and out.get("formula"):
            raise DataRuleError(tr("{other} rechnet mit diesem Feld - es kann nicht selbst berechnet werden.",
                                   other=other))
    return out


def clean_definition(spec: dict, *, existing=None, siblings=None) -> dict:
    """
    Eine Felddefinition pruefen - aus der Oberflaeche, dem Anpassungspaket oder einer Sicherung.

    Beim Aendern (`existing`) bleiben Tabelle, Name und Art fest: daran haengen gespeicherte
    Werte, Filter in Adressen und Anpassungspakete anderer Instanzen.
    """
    if not isinstance(spec, dict):
        raise DataRuleError(tr("Eine Felddefinition ist ein Objekt."))
    if existing is not None:
        table, name, kind = existing.table, existing.name, existing.kind
        for key, fixed in (("table", table), ("name", name), ("kind", kind)):
            if key in spec and spec[key] != fixed:
                raise DataRuleError(tr("{key} lässt sich nach dem Anlegen nicht ändern.", key=key))
    else:
        table, name, kind = spec.get("table"), spec.get("name"), spec.get("kind")
        if not isinstance(table, str) or customizable(table) is None:
            raise DataRuleError(tr("Die Tabelle {table} erlaubt keine Zusatzfelder.", table=repr(table)))
        if not isinstance(name, str) or not NAME.match(name):
            raise DataRuleError(tr("Der Name muss mit x_ beginnen und darf nur a-z, 0-9 und _ enthalten "
                                   "(höchstens 40 Zeichen)."))
        if kind not in KINDS:
            raise DataRuleError(tr("Unbekannte Art {kind}.", kind=repr(kind)))
    out = {
        "table": table,
        "name": name,
        "kind": kind,
        "label_de": _text(spec, "label_de", LIMITS["label"], required=True)
        if existing is None or "label_de" in spec else existing.label_de,
        "label_en": _text(spec, "label_en", LIMITS["label"]) if existing is None or "label_en" in spec
        else existing.label_en,
    }
    for flag in ("required", "in_list"):
        value = spec.get(flag, getattr(existing, flag, False) if existing is not None else False)
        if not isinstance(value, bool):
            raise DataRuleError(tr("{key} ist ja oder nein.", key=flag))
        out[flag] = value
    if existing is None or "options" in spec:
        out["options"] = clean_options(kind, spec.get("options"), table=table)
    else:
        out["options"] = existing.options
    if existing is None or "rules" in spec:
        out["rules"] = clean_rules(spec.get("rules"), table=table, name=name, kind=kind, siblings=siblings)
    else:
        out["rules"] = existing.rules or {}
    if out["rules"].get("formula"):
        out["required"] = False  # berechnet: der Server fuellt es, Pflicht waere sinnlos
    return out


def describe(field) -> dict:
    """Ein Feld, wie Oberflaeche, MCP und Anpassungspaket es sehen."""
    return {
        "id": str(field.id),
        "table": field.table,
        "name": field.name,
        "label_de": field.label_de,
        "label_en": field.label_en,
        "kind": field.kind,
        "required": field.required,
        "in_list": field.in_list,
        "position": field.position,
        "options": field.options or {},
        "rules": field.rules or {},
    }


def save_definition(spec: dict, *, existing=None, siblings=None):
    """Pruefen und speichern - ein neues Feld kommt ans Ende seiner Tabelle."""
    from django.db.models import Max

    from core.backend.platform.models import CustomField

    data = clean_definition(spec, existing=existing, siblings=siblings)
    if existing is not None:
        before = (existing.rules or {}).get("formula")
        for key in ("label_de", "label_en", "required", "in_list", "options", "rules"):
            setattr(existing, key, data[key])
        existing.save()
        if data["rules"].get("formula") != before and data["rules"].get("formula"):
            recompute_all(existing.table)
        return existing
    if CustomField.objects.filter(table=data["table"], name=data["name"]).exists():
        raise DataRuleError(tr("Das Feld {name} gibt es an dieser Tabelle schon.", name=data["name"]))
    if CustomField.objects.filter(table=data["table"]).count() >= LIMITS["fields_per_table"]:
        raise DataRuleError(tr("Höchstens {max} Zusatzfelder je Tabelle.", max=LIMITS["fields_per_table"]))
    last = CustomField.objects.filter(table=data["table"]).aggregate(m=Max("position"))["m"]
    field = CustomField.objects.create(**data, position=(last + 1) if last is not None else 0)
    if data["rules"].get("formula"):
        recompute_all(field.table)
    return field


# --- Pruefungen beim Speichern -------------------------------------------------------------------

#: Hoechstens so viele Pruefungen je Tabelle - jede laeuft bei jedem Speichern.
MAX_CHECKS = 30


def describe_check(check) -> dict:
    return {"id": str(check.id), "table": check.table, "condition": check.condition,
            "message_de": check.message_de, "message_en": check.message_en}


def clean_checks(table: str, items, *, siblings=None) -> list[dict]:
    """Die Pruefungen einer Tabelle: je eine Bedingung und eine Meldung (Deutsch, wahlweise Englisch)."""
    if customizable(table) is None:
        raise DataRuleError(tr("Die Tabelle {table} erlaubt keine Zusatzfelder.", table=repr(table)))
    if not isinstance(items, list):
        raise DataRuleError(tr("Erwartet wird eine Liste von Prüfungen."))
    if len(items) > MAX_CHECKS:
        raise DataRuleError(tr("Höchstens {max} Prüfungen je Tabelle.", max=MAX_CHECKS))
    types = {key: custom_rules.TYPE_OF_KIND[entry["kind"]] for key, entry in table_kinds(table, siblings).items()}
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise DataRuleError(tr("Eine Prüfung braucht eine Bedingung und eine Meldung."))
        condition = custom_rules.clean_condition(item.get("condition"), types)
        if condition is None:
            raise DataRuleError(tr("Eine Prüfung braucht eine Bedingung und eine Meldung."))
        out.append({"condition": condition,
                    "message_de": _text(item, "message_de", 200, required=True),
                    "message_en": _text(item, "message_en", 200)})
    return out


def save_checks(table: str, items, *, siblings=None) -> list:
    """Die Pruefungen einer Tabelle ersetzen - erst alles pruefen, dann schreiben."""
    from core.backend.platform.models import CustomCheck

    cleaned = clean_checks(table, items, siblings=siblings)
    CustomCheck.objects.filter(table=table).delete()
    return [CustomCheck.objects.create(table=table, position=index, **item) for index, item in enumerate(cleaned)]


# --- Anpassungspaket -----------------------------------------------------------------------------


def import_definitions(specs, checks=None, views=None) -> dict:
    """
    Ein Anpassungspaket einspielen: neue Felder anlegen, vorhandene (gleiche Tabelle und Name)
    aendern; die Pruefungen der Tabellen, die das Paket nennt, ersetzen; Ansichten fuer alle
    (gleiche Liste und Name) anlegen oder aendern. Erst alles pruefen, dann schreiben - eine halbe
    Uebernahme gibt es nicht.
    """
    from django.db import transaction

    from core.backend.platform.models import CustomField
    from core.backend.platform.views_api import clean_view, save_shared_view

    if not isinstance(specs, list):
        raise DataRuleError(tr("Erwartet wird eine Liste von Feldern."))
    if len(specs) > LIMITS["fields_per_table"] * 20:
        raise DataRuleError(tr("Zu viele Felder in einem Paket."))
    plan, seen = [], set()
    for spec in specs:
        if not isinstance(spec, dict):
            raise DataRuleError(tr("Eine Felddefinition ist ein Objekt."))
        key = (spec.get("table"), spec.get("name"))
        if key in seen:
            raise DataRuleError(tr("Das Feld {name} steht zweimal im Paket.", name=str(spec.get("name"))))
        seen.add(key)
        existing = CustomField.objects.filter(table=key[0], name=key[1]).first() if all(
            isinstance(k, str) for k in key) else None
        if existing is not None and spec.get("kind") not in (None, existing.kind):
            raise DataRuleError(tr("{name}: die Art lässt sich nicht ändern.", name=existing.name))
        body = {k: v for k, v in spec.items() if k not in ("table", "name", "kind")} if existing else spec
        clean_definition(body, existing=existing, siblings=specs)
        plan.append((body, existing))
    check_plan = {}
    for entry in checks or []:
        if not isinstance(entry, dict) or not isinstance(entry.get("table"), str):
            raise DataRuleError(tr("Eine Prüfung braucht eine Bedingung und eine Meldung."))
        check_plan.setdefault(entry["table"], []).append(entry)
    for table, items in check_plan.items():
        clean_checks(table, items, siblings=specs)
    if views is not None and not isinstance(views, list):
        raise DataRuleError(tr("Erwartet wird eine Liste von Ansichten."))
    view_plan = [clean_view(view) for view in views or []]
    created = updated = 0
    with transaction.atomic():
        for body, existing in plan:
            save_definition(body, existing=existing, siblings=specs)
            if existing is None:
                created += 1
            else:
                updated += 1
        for table, items in check_plan.items():
            save_checks(table, items, siblings=specs)
        for view in view_plan:
            save_shared_view(view)
    return {"created": created, "updated": updated, "checks": sum(map(len, check_plan.values())),
            "views": len(view_plan)}
