"""
Eigene Tabellen (Core 1.3.4, Stufe 4) - wie eine kleine App ohne Code.

Ein Admin legt unter Einstellungen → Eigene Tabellen eine Tabelle an (`CustomTable`): Name,
Bezeichnung, Symbol, Nummernkreis, wer lesen und wer schreiben darf. Ihre **Felder sind
Zusatzfelder** (`CustomField` mit `table = t_<slug>`), ihre Zeilen `CustomRecord`. Es gibt also
keine zweite Feldlogik: Pruefung, Pflicht, Regeln, berechnete Werte, Pruefungen beim Speichern,
Filter, Suche, Sortierung, Ansichten, Verweise, Sicherung und MCP kommen aus `custom_fields.py`.

**Zur Laufzeit in der Registry.** Je eigene Tabelle eine `Table` (Modell `CustomRecord`, eingegrenzt
mit `fixed = {"table_id": …}`, `customizable`, `scope="shared"`, `row_href = /daten/<slug>/{id}`)
unter ihrem Namen - so ist sie fuer `/api/db`, Verweise und alles, was die Registry liest, eine
Tabelle wie jede andere (`registry.set_dynamic_tables`). Eingelesen wird beim ersten Bedarf und
neu, sobald sich die Definitionen aendern: `ensure_current` vergleicht einen Stempel (Anzahl und
juengste Aenderung der Tabellen) mit dem zuletzt eingelesenen. Die Middleware ruft es vor jeder
Anfrage an `/api` und `/mcp` (eine kleine Abfrage) - so sieht jeder Arbeitsprozess eine Tabelle,
die ein anderer angelegt hat, ohne Neustart; wer selbst aendert, liest sofort neu (`force`).

**Rechte.** Gruppen von Django beim Namen, `*` fuer alle, `@admin` nur Administratoren - dieselben
Merker wie die Freigabe der Module (`registry/access.py`). Schreiben schliesst Lesen ein,
Administratoren duerfen immer, Portal-Konten nie. Durchgesetzt in `/api/db` (`Table.access`:
ohne Leserecht 404, ohne Schreibrecht 403) und damit ueberall, wo `readable`/`base_queryset` gilt
(Verweise, Sicherung, MCP).

**Nummernkreis.** `counter` an der Tabelle wird in einer Anweisung erhoeht (`UPDATE … SET counter
= counter + 1`) - die Zeile ist danach bis zum Ende der Transaktion gesperrt, ein zweites Anlegen
wartet. Dazu eine Eindeutigkeit (Tabelle, Nummer) in der Datenbank.

**Verwalten** nur Admins, nur mit Sitzung (`platform/custom_tables_api.py`); eine Tabelle mit Daten
loeschen nur frisch angemeldet und mit ihrem Namen als Bestaetigung.
"""

from __future__ import annotations

import logging
import re
import threading

from django.db import transaction
from django.db.models import Count, F, Max

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

logger = logging.getLogger(__name__)

#: `t_` + Kleinbuchstaben, Ziffern, einzelne `_` - ohne `t_` steht es in der Adresse (`/daten/fahrzeuge`).
NAME = re.compile(r"^t_[a-z][a-z0-9]*(?:_[a-z0-9]+)*\Z")
NAME_MAX = 32
#: Vor der Nummer: Grossbuchstaben und Ziffern, mit einem Buchstaben vorn.
PREFIX = re.compile(r"^[A-Z][A-Z0-9]{0,7}\Z")
#: Ein Name eines Symbols der Oberflaeche (`ICON_NAMES`) - welche es gibt, weiss nur sie; ein
#: unbekannter Name wird dort ein neutrales Kaestchen.
ICON = re.compile(r"^[A-Z][A-Za-z0-9]{1,39}\Z")
EVERYONE, ADMINS = "*", "@admin"
LIMITS = {"tables": 100, "label": 80, "groups": 50, "group": 150}
#: Was ein Titel sein kann - ein Verweis oder Langtext benennt keinen Datensatz.
TITLE_KINDS = ("text", "number", "date", "choice")

COLUMNS = ("id", "number", "display_id", "title", "user_id", "created_at", "updated_at")


def slug_of(name: str) -> str:
    return name[2:]


def compose(prefix: str, number: int) -> str:
    """`FZ` + 7 -> `FZ7`; ohne Vorsilbe nur die Zahl."""
    return f"{prefix or ''}{number}"


def reserve_number(table_id, company_id=None) -> int:
    """
    Die naechste Nummer einer Tabelle - in der Transaktion des Aufrufers. Die Erhoehung ist eine
    Anweisung: zwei gleichzeitige Aufrufe bekommen zwei Nummern, der zweite wartet auf den ersten.
    Mit `company_id`: der eigene Kreis dieses Unternehmens (Core 1.3.8, `CustomTableCounter`).
    """
    from core.backend.platform.models import CustomTable, CustomTableCounter

    if company_id is not None:
        if not CustomTable.objects.filter(pk=table_id).exists():
            raise DataRuleError(tr("Diese Tabelle gibt es nicht."))
        CustomTableCounter.objects.get_or_create(table_id=table_id, company_id=company_id)
        CustomTableCounter.objects.filter(table_id=table_id, company_id=company_id).update(counter=F("counter") + 1)
        return CustomTableCounter.objects.filter(table_id=table_id, company_id=company_id).values_list(
            "counter", flat=True).get()
    if not CustomTable.objects.filter(pk=table_id).update(counter=F("counter") + 1):
        raise DataRuleError(tr("Diese Tabelle gibt es nicht."))
    return CustomTable.objects.filter(pk=table_id).values_list("counter", flat=True).get()


# --- Rechte ------------------------------------------------------------------------------------


def _groups(user) -> set[str]:
    cached = getattr(user, "_custom_table_groups", None)
    if cached is None:
        cached = set(user.groups.values_list("name", flat=True))
        try:
            user._custom_table_groups = cached
        except AttributeError:
            pass
    return cached


def _allows(spec, user) -> bool:
    spec = list(spec or [])
    if EVERYONE in spec:
        return True
    if ADMINS in spec:
        return False
    return bool(_groups(user) & set(spec))


def level_for(read_groups, write_groups, user) -> str | None:
    """`"write"`, `"read"` oder `None` - Administratoren schreiben immer, Portal-Konten nie."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    portal = getattr(user, "_custom_table_portal", None)
    if portal is None:
        from core.backend.platform.portal import is_portal

        portal = is_portal(user)
        try:
            user._custom_table_portal = portal
        except AttributeError:
            pass
    if portal:
        return None
    if getattr(user, "is_staff", False):
        return "write"
    if _allows(write_groups, user):
        return "write"
    if _allows(read_groups, user):
        return "read"
    return None


class Access:
    """`Table.access` einer eigenen Tabelle - vergleichbar, damit `Table` gleich bleibt, wenn nichts aendert."""

    def __init__(self, read_groups, write_groups):
        self.read_groups = tuple(read_groups or ())
        self.write_groups = tuple(write_groups or ())

    def __call__(self, user):
        return level_for(self.read_groups, self.write_groups, user)

    def __eq__(self, other):
        return isinstance(other, Access) and (self.read_groups, self.write_groups) == (other.read_groups,
                                                                                    other.write_groups)

    def __hash__(self):
        return hash((self.read_groups, self.write_groups))


def level(definition, user) -> str | None:
    return level_for(definition.read_groups, definition.write_groups, user)


# --- Registry ----------------------------------------------------------------------------------

_lock = threading.Lock()
_stamp: tuple | None = None


def table_for(definition):
    """Die `Table` einer eigenen Tabelle - was `/api/db`, Verweise und Sicherung von ihr wissen."""
    from core.backend.database.tables import Table
    from core.backend.platform.models import CustomRecord

    return Table(
        CustomRecord,
        COLUMNS,
        readonly=COLUMNS,
        fixed={"table_id": definition.id},
        scope="shared",
        search=("display_id", "title"),
        customizable=True,
        label=definition.plural_de,
        label_columns=("title",),
        row_href=f"/daten/{slug_of(definition.name)}/{{id}}",
        access=Access(definition.read_groups, definition.write_groups),
        on_values=update_title,
        # Je Unternehmen (Core 1.3.5): nur die Datensaetze der Unternehmen, die das Konto sieht.
        company_scoped=definition.per_company,
    )


def current_stamp() -> tuple:
    from core.backend.platform.models import CustomTable

    found = CustomTable.objects.aggregate(n=Count("id"), last=Max("updated_at"))
    return found["n"], found["last"]


def ensure_current(*, force: bool = False) -> None:
    """
    Die Registry auf den Stand der Datenbank bringen - ohne Neustart, in jedem Prozess. Vor der
    ersten Migration (keine Tabelle `core_customtable`) tut es nichts.
    """
    global _stamp
    from django.db.utils import DatabaseError

    from core.backend import registry
    from core.backend.platform.models import CustomTable

    try:
        stamp = current_stamp()
    except DatabaseError:
        return
    if not force and stamp == _stamp:
        return
    with _lock:
        tables = {definition.name: table_for(definition) for definition in CustomTable.objects.all()}
        skipped = registry.set_dynamic_tables(tables)
        for name in skipped:
            logger.warning("Eigene Tabelle %s: der Name ist schon belegt - sie bleibt aus.", name)
        _stamp = stamp


def forget() -> None:
    """Nach Tests: alles aus der Registry, beim naechsten Bedarf neu einlesen."""
    global _stamp
    from core.backend import registry

    registry.set_dynamic_tables({})
    _stamp = None


class SyncMiddleware:
    """Vor jeder Anfrage an `/api` und `/mcp`: die eigenen Tabellen auf dem Stand der Datenbank."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Nicht `/api/health`: das antwortet ohne Datenbank (Banner, Installer).
        if request.path.startswith(("/api/", "/mcp")) and request.path != "/api/health":
            ensure_current()
        return self.get_response(request)


def definition_of(name: str):
    from core.backend.platform.models import CustomTable

    return CustomTable.objects.filter(name=name).first() if isinstance(name, str) and NAME.match(name) else None


def is_custom(name: str) -> bool:
    from core.backend import registry

    return name in registry.DYNAMIC_TABLES


# --- Titel -------------------------------------------------------------------------------------


def title_text(field, value) -> str:
    """Der Wert des benennenden Felds als Text - Auswahl mit ihrer Bezeichnung."""
    if value is None:
        return ""
    if field.kind == "choice":
        for choice in (field.options or {}).get("choices") or []:
            if choice.get("value") == value:
                return choice.get("label_de") or str(value)
    if field.kind == "number" and isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)[:255]


def update_title(row) -> None:
    """`CustomRecord.title` aus dem benennenden Feld nachfuehren - nach jedem Schreiben der Werte."""
    from core.backend.database import custom_fields
    from core.backend.platform.models import CustomField, CustomRecord

    definition = row.table
    title = ""
    if definition.title_field:
        field = CustomField.objects.filter(table=definition.name, name=definition.title_field).first()
        if field is not None:
            value = custom_fields.values_for(definition.name, [row.pk], [field]).get(str(row.pk), {}).get(field.name)
            title = title_text(field, value)
    if title != row.title:
        CustomRecord.objects.filter(pk=row.pk).update(title=title)
        row.title = title


def update_titles(definition) -> None:
    """Alle Titel einer Tabelle - nach einem anderen benennenden Feld."""
    from core.backend.database import custom_fields
    from core.backend.platform.models import CustomField, CustomRecord

    field = CustomField.objects.filter(table=definition.name, name=definition.title_field).first() \
        if definition.title_field else None
    if field is None:
        CustomRecord.objects.filter(table=definition).exclude(title="").update(title="")
        return
    ids = list(CustomRecord.objects.filter(table=definition).values_list("pk", flat=True))
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        found = custom_fields.values_for(definition.name, chunk, [field])
        for pk in chunk:
            title = title_text(field, found.get(str(pk), {}).get(field.name))
            CustomRecord.objects.filter(pk=pk).exclude(title=title).update(title=title)


def update_display_ids(definition) -> None:
    """
    Nach einer anderen Vorsilbe: jede Kennung neu (`FZ7` -> `KFZ7`). Ein Kurzzeichen des Unternehmens davor
    (`OM-FZ7`, Core 1.3.8) bleibt stehen - es gehoert zur Nummer, nicht zur Tabelle.
    """
    from django.db.models import CharField, Q, Value
    from django.db.models.functions import Cast, Concat

    from core.backend.platform.models import Company, CustomRecord

    rows = CustomRecord.objects.filter(table=definition)
    marked = Q()
    for company_id, short in Company.objects.exclude(short="").values_list("pk", "short"):
        own = Q(company_id=company_id, display_id__startswith=f"{short}-")
        rows.filter(own).update(display_id=Concat(Value(f"{short}-{definition.prefix or ''}"), Cast("number", CharField())))
        marked |= own
    rows.exclude(marked).update(display_id=Concat(Value(definition.prefix or ""), Cast("number", CharField())))


# --- Definitionen ------------------------------------------------------------------------------


def _text(spec: dict, key: str, *, required: bool = False, limit: int = LIMITS["label"]) -> str:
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
    if any(ord(c) < 32 for c in value):
        raise DataRuleError(tr("{key} enthält Steuerzeichen.", key=key))
    return value


def clean_groups(raw, key: str) -> list[str]:
    """Gruppen beim Namen, `*` oder `@admin` - ein Merker steht allein (wie `registry/access.with_groups`)."""
    if raw in (None, ""):
        return [EVERYONE]
    if not isinstance(raw, list) or len(raw) > LIMITS["groups"]:
        raise DataRuleError(tr("{key} ist eine Liste von Gruppen.", key=key))
    out = []
    for item in raw:
        if not isinstance(item, str) or not item.strip() or len(item) > LIMITS["group"] \
                or any(ord(c) < 32 for c in item):
            raise DataRuleError(tr("{key} enthält eine ungültige Gruppe.", key=key))
        if item.strip() not in out:
            out.append(item.strip())
    for marker in (EVERYONE, ADMINS):
        if marker in out:
            return [marker]
    return sorted(out) or [ADMINS]


def clean_definition(spec, *, existing=None) -> dict:
    """
    Eine Tabellendefinition pruefen - aus der Oberflaeche, dem Anpassungspaket oder einer Sicherung.
    Beim Aendern bleibt `name` fest.
    """
    from core.backend.platform.models import CustomField

    if not isinstance(spec, dict):
        raise DataRuleError(tr("Eine Tabellendefinition ist ein Objekt."))
    if existing is not None:
        name = existing.name
        if "name" in spec and spec["name"] != name:
            raise DataRuleError(tr("{key} lässt sich nach dem Anlegen nicht ändern.", key="name"))
    else:
        name = spec.get("name")
        if not isinstance(name, str) or len(name) > NAME_MAX or not NAME.match(name):
            raise DataRuleError(tr("Der Name muss mit t_ beginnen und darf nur a-z, 0-9 und einzelne _ enthalten "
                                   "(höchstens {max} Zeichen).", max=NAME_MAX))
        from core.backend import registry

        if name in registry.TABLES and name not in registry.DYNAMIC_TABLES:
            raise DataRuleError(tr("Den Namen {name} gibt es schon.", name=name))

    def text(key, required=False):
        if existing is not None and key not in spec:
            return getattr(existing, key)
        return _text(spec, key, required=required)

    out = {
        "name": name,
        "label_de": text("label_de", True),
        "label_en": text("label_en"),
        "plural_de": text("plural_de", True),
        "plural_en": text("plural_en"),
    }
    icon = spec.get("icon", existing.icon if existing is not None else "Database")
    if not isinstance(icon, str) or not ICON.match(icon):
        raise DataRuleError(tr("Unbekanntes Symbol {icon}.", icon=repr(icon)))
    out["icon"] = icon
    prefix = spec.get("prefix", existing.prefix if existing is not None else "")
    prefix = "" if prefix is None else prefix
    if not isinstance(prefix, str) or (prefix and not PREFIX.match(prefix)):
        raise DataRuleError(tr("Die Vorsilbe besteht aus Großbuchstaben und Ziffern, vorn ein Buchstabe "
                               "(höchstens 8 Zeichen)."))
    out["prefix"] = prefix
    title = spec.get("title_field", existing.title_field if existing is not None else "")
    title = "" if title is None else title
    if not isinstance(title, str):
        raise DataRuleError(tr("Das benennende Feld ist ein Feld der Tabelle."))
    if title:
        field = CustomField.objects.filter(table=name, name=title).first()
        if field is None or field.kind not in TITLE_KINDS:
            raise DataRuleError(tr("Das benennende Feld ist ein Feld der Tabelle - Text, Zahl, Datum oder Auswahl."))
    out["title_field"] = title
    for key in ("read_groups", "write_groups"):
        if existing is not None and key not in spec:
            out[key] = getattr(existing, key)
        else:
            out[key] = clean_groups(spec.get(key), key)
    in_menu = spec.get("in_menu", existing.in_menu if existing is not None else True)
    if not isinstance(in_menu, bool):
        raise DataRuleError(tr("{key} ist ja oder nein.", key="in_menu"))
    out["in_menu"] = in_menu
    per_company = spec.get("per_company", existing.per_company if existing is not None else False)
    if not isinstance(per_company, bool):
        raise DataRuleError(tr("{key} ist ja oder nein.", key="per_company"))
    out["per_company"] = per_company
    return out


def save_definition(spec, *, existing=None):
    """Pruefen und speichern - danach sofort neu einlesen (dieser Prozess); andere folgen am Stempel."""
    from core.backend.platform.models import CustomTable

    data = clean_definition(spec, existing=existing)
    with transaction.atomic():
        if existing is None:
            if CustomTable.objects.filter(name=data["name"]).exists():
                raise DataRuleError(tr("Den Namen {name} gibt es schon.", name=data["name"]))
            if CustomTable.objects.count() >= LIMITS["tables"]:
                raise DataRuleError(tr("Höchstens {max} eigene Tabellen.", max=LIMITS["tables"]))
            last = CustomTable.objects.aggregate(m=Max("position"))["m"]
            definition = CustomTable.objects.create(**data, position=(last + 1) if last is not None else 0)
        else:
            before = (existing.prefix, existing.title_field)
            for key, value in data.items():
                setattr(existing, key, value)
            existing.save()
            definition = existing
            if before[0] != definition.prefix:
                update_display_ids(definition)
            if before[1] != definition.title_field:
                update_titles(definition)
    ensure_current(force=True)
    return definition


def references_to(name: str):
    """Zusatzfelder anderer Tabellen, die auf diese zeigen - sie haengen an ihr."""
    from core.backend.platform.models import CustomField

    return [f for f in CustomField.objects.filter(kind="reference").exclude(table=name)
            if (f.options or {}).get("target") == name]


def delete_table(definition) -> int:
    """
    Eine Tabelle samt allem, was an ihr haengt: Werte, Felder, Pruefungen, Ansichten, Datensaetze.
    Zeigen Felder anderer Tabellen auf sie, erst diese loeschen - ein Verweis ins Leere waere still.
    """
    from core.backend.platform.models import CustomCheck, CustomField, CustomFieldValue, SavedView

    pointing = references_to(definition.name)
    if pointing:
        raise DataRuleError(tr("Diese Felder zeigen auf die Tabelle - erst sie löschen: {fields}.",
                               fields=", ".join(f"{f.table}.{f.name}" for f in pointing)))
    with transaction.atomic():
        count = definition.records.count()
        CustomFieldValue.objects.filter(field__table=definition.name).delete()
        CustomField.objects.filter(table=definition.name).delete()
        CustomCheck.objects.filter(table=definition.name).delete()
        SavedView.objects.filter(list_key=definition.name).delete()
        definition.records.all().delete()
        definition.delete()
    ensure_current(force=True)
    return count


def describe(definition, user=None, *, counts: dict | None = None) -> dict:
    """Eine Tabelle, wie Oberflaeche, MCP und Anpassungspaket sie sehen - Gruppen nur fuer Admins."""
    from django.utils import translation

    english = (translation.get_language() or "de").startswith("en")
    out = {
        "id": str(definition.id),
        "name": definition.name,
        "slug": slug_of(definition.name),
        "label_de": definition.label_de,
        "label_en": definition.label_en,
        "plural_de": definition.plural_de,
        "plural_en": definition.plural_en,
        "label": (definition.label_en if english and definition.label_en else definition.label_de),
        "plural": (definition.plural_en if english and definition.plural_en else definition.plural_de),
        "icon": definition.icon,
        "prefix": definition.prefix,
        "title_field": definition.title_field,
        "in_menu": definition.in_menu,
        "per_company": definition.per_company,
        "position": definition.position,
    }
    if user is not None:
        out["can_write"] = level(definition, user) == "write"
        if getattr(user, "is_staff", False):
            out["read_groups"] = list(definition.read_groups or [])
            out["write_groups"] = list(definition.write_groups or [])
            if counts is not None:
                out["records"] = counts.get(definition.id, 0)
    return out


def localized(name: str) -> str | None:
    """Die Mehrzahl einer eigenen Tabelle in der Sprache der Anfrage - fuer Listen der Zusatzfelder."""
    from django.utils import translation

    definition = definition_of(name)
    if definition is None:
        return None
    english = (translation.get_language() or "de").startswith("en")
    return definition.plural_en if english and definition.plural_en else definition.plural_de


#: Was eine Definition im Anpassungspaket und in der Sicherung traegt.
PACKAGE_KEYS = ("name", "label_de", "label_en", "plural_de", "plural_en", "icon", "prefix", "title_field",
                "read_groups", "write_groups", "in_menu", "per_company")


def package_entry(definition) -> dict:
    return {key: getattr(definition, key) for key in PACKAGE_KEYS}


def import_package(tables, fields=None, checks=None, views=None) -> dict:
    """
    Ein Anpassungspaket mit eigenen Tabellen einspielen: erst die Tabellen anlegen oder (gleicher Name)
    aendern, dann ihre Felder, Pruefungen und Ansichten (`custom_fields.import_definitions`) - und erst
    danach das benennende Feld, das es vorher noch nicht gab. Alles oder nichts.
    """
    from core.backend.database import custom_fields
    from core.backend.platform.models import CustomTable

    if not isinstance(tables, list) or len(tables) > LIMITS["tables"]:
        raise DataRuleError(tr("Erwartet wird eine Liste von Tabellen."))
    names = set()
    for spec in tables:
        if not isinstance(spec, dict):
            raise DataRuleError(tr("Eine Tabellendefinition ist ein Objekt."))
        if spec.get("name") in names:
            raise DataRuleError(tr("Die Tabelle {name} steht zweimal im Paket.", name=str(spec.get("name"))))
        names.add(spec.get("name"))
    created = updated = 0
    try:
        with transaction.atomic():
            later = []
            for spec in tables:
                existing = CustomTable.objects.filter(name=spec.get("name")).first() \
                    if isinstance(spec.get("name"), str) else None
                body = {k: v for k, v in spec.items() if k in PACKAGE_KEYS and k != "title_field"}
                if existing is not None:
                    body.pop("name", None)
                definition = save_definition(body, existing=existing)
                later.append((definition, spec.get("title_field") or ""))
                created, updated = (created + 1, updated) if existing is None else (created, updated + 1)
            result = custom_fields.import_definitions(fields or [], checks, views)
            for definition, title in later:
                if title != definition.title_field:
                    save_definition({"title_field": title}, existing=definition)
    except Exception:
        # Zurueckgerollt: die Registry vergisst, was nur in der Transaktion stand.
        ensure_current(force=True)
        raise
    return {"tables_created": created, "tables_updated": updated, **result}


def restore_title_fields(rows) -> None:
    """Nach dem Einspielen der Felder (Sicherung): das benennende Feld je Tabelle, wenn es das Feld gibt."""
    from core.backend.platform.models import CustomField, CustomTable

    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("title_field"), str) or not row["title_field"]:
            continue
        definition = CustomTable.objects.filter(name=row.get("name")).first()
        if definition is not None and definition.title_field != row["title_field"] \
                and CustomField.objects.filter(table=definition.name, name=row["title_field"]).exists():
            save_definition({"title_field": row["title_field"]}, existing=definition)


# --- MCP -----------------------------------------------------------------------------------------


def _mcp_table(user, arguments: dict, *, write: bool = False):
    from core.backend import registry
    from core.backend.database import custom_fields
    from core.backend.registry import McpToolError

    ensure_current()
    name = arguments.get("table")
    if not isinstance(name, str) or name not in registry.DYNAMIC_TABLES or not custom_fields.readable(name, user):
        raise McpToolError(tr("Die eigene Tabelle {table} gibt es nicht. Erst custom_tables_describe aufrufen.",
                              table=repr(name)))
    if write and not custom_fields.writable(name, user):
        raise McpToolError(tr("In diese Tabelle darfst du nicht schreiben."))
    return name, registry.TABLES[name]


def _record(name: str, table, row) -> dict:
    from core.backend.database import custom_fields
    from core.backend.database.db_api import serialize

    return custom_fields.attach(name, [serialize(row, table)])[0]


def mcp_describe(user, arguments):
    from core.backend import registry
    from core.backend.database import custom_fields
    from core.backend.platform.models import CustomTable

    ensure_current()
    out = []
    for definition in CustomTable.objects.all():
        if definition.name not in registry.DYNAMIC_TABLES or not custom_fields.readable(definition.name, user):
            continue
        out.append({**describe(definition, user),
                    "fields": [custom_fields.describe(f) for f in custom_fields.fields_for(definition.name)]})
    return {"tables": out}


def mcp_list(user, arguments):
    from core.backend.database.db_api import apply_search, base_queryset
    from core.backend.registry import McpToolError

    name, table = _mcp_table(user, arguments)
    queryset = base_queryset(table, user)
    query = arguments.get("q")
    if query not in (None, ""):
        if not isinstance(query, str) or len(query) > 200:
            raise McpToolError(tr("q ist ein kurzer Text."))
        queryset = apply_search(queryset, table, {"q": query}, name)
    limit = arguments.get("limit", 50)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
        raise McpToolError(tr("limit liegt zwischen 1 und 200."))
    rows = list(queryset.order_by("-number")[:limit])
    return {"table": name, "rows": [_record(name, table, row) for row in rows]}


def mcp_create(user, arguments):
    from core.backend.database import custom_fields
    from core.backend.database.actor import acting_as
    from core.backend.platform.models import CustomRecord
    from core.backend.registry import McpToolError

    name, table = _mcp_table(user, arguments, write=True)
    values = arguments.get("values") or {}
    if not isinstance(values, dict):
        raise McpToolError(tr("values muss ein Objekt mit Feldern x_… sein."))
    from ninja.errors import HttpError

    from core.backend.database import companies

    try:
        # Je Unternehmen (Core 1.3.5): `company_id` nur eines, das das Konto sieht; sonst das gewaehlte.
        company = companies.creation_company(user, arguments.get("company_id") if table.company_scoped else None)
    except HttpError as error:
        raise McpToolError(error.message) from error
    try:
        cleaned = custom_fields.clean(name, values, user, creating=True)
        with acting_as(user):
            row = CustomRecord.objects.create(table_id=table.fixed["table_id"], user=user, company=company)
            custom_fields.write(row.pk, cleaned)
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    row.refresh_from_db()
    return _record(name, table, row)


def mcp_delete(user, arguments):
    import uuid

    from core.backend.database.actor import acting_as
    from core.backend.database.db_api import base_queryset
    from core.backend.registry import McpToolError

    name, table = _mcp_table(user, arguments, write=True)
    try:
        pk = uuid.UUID(str(arguments.get("id")))
    except (ValueError, TypeError):
        pk = None
    # Wie `/api/db` DELETE: nur Zeilen, die das Konto aendern darf - eine Freigabe zum Lesen reicht nicht.
    row = base_queryset(table, user, write=True).filter(pk=pk).first() if pk else None
    if row is not None and table.sharable and row.user_id != user.pk:
        row = None  # eine geteilte Zeile loescht nur ihr Besitzer
    if row is None:
        raise McpToolError(tr("In {table} gibt es keine Zeile mit der id {id}.", table=name, id=repr(arguments.get("id"))))
    with acting_as(user):
        row.delete()
    return {"table": name, "id": str(pk), "deleted": True}


def mcp_tools():
    from core.backend.registry import McpTool

    table = {"type": "string", "description": "Name der eigenen Tabelle, etwa t_fahrzeuge"}
    return [
        McpTool(
            name="custom_tables_describe", title="Eigene Tabellen ansehen",
            description="Welche eigenen Tabellen (t_…) es gibt, mit ihren Feldern (x_…) - Art, Pflicht, Auswahlen, "
                        "Verweisziel - und ob du schreiben darfst.",
            input_schema={"type": "object", "properties": {}},
            handler=mcp_describe,
        ),
        McpTool(
            name="custom_records_list", title="Datensätze einer eigenen Tabelle",
            description="Die neuesten Datensätze einer eigenen Tabelle, wahlweise gesucht (q) in Nummer, Titel und "
                        "Textfeldern.",
            input_schema={"type": "object", "properties": {
                "table": table, "q": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 200}},
                "required": ["table"]},
            handler=mcp_list,
        ),
        McpTool(
            name="custom_records_create", title="Datensatz anlegen",
            description="Einen Datensatz in einer eigenen Tabelle anlegen: values = {\"x_feld\": wert}. Ändern mit "
                        "custom_fields_set (table, id, values).",
            input_schema={"type": "object", "properties": {
                "table": table, "values": {"type": "object"},
                "company_id": {"type": "string", "description": "Unternehmen (nur bei Tabellen je Unternehmen); "
                                                               "ohne: das gewaehlte"}},
                "required": ["table", "values"]},
            handler=mcp_create,
            writes=True,
        ),
        McpTool(
            name="custom_records_delete", title="Datensatz löschen",
            description="Einen Datensatz einer eigenen Tabelle löschen - samt seinen Werten.",
            input_schema={"type": "object", "properties": {"table": table, "id": {"type": "string"}},
                          "required": ["table", "id"]},
            handler=mcp_delete,
            writes=True,
        ),
    ]
