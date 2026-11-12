"""
One endpoint per table, speaking the dialect the browser already speaks.

`GET  /api/db/script_sections?script_id=eq.<id>&order=section_order.asc`
`POST /api/db/scripts`                      body: a row, or a list of rows
`PATCH /api/db/learning_progress?id=eq.<id>` body: the fields to change
`DELETE /api/db/scripts?id=eq.<id>`

Everything is scoped to the signed-in user before a filter is even looked at -
except tables a module declares `scope="shared"`: those every signed-in
account sees in full (the CRM, where a team calls the same leads).

Lesen kennt ausserdem `q=<text>` (Suche ueber `Table.search`), `offset=<n>`
zum Blaettern und `count=exact`, das die Gesamtzahl ohne `limit`/`offset` im
Kopf `X-Total-Count` mitschickt.

Diese Datei kennt **kein einziges Modell**. Was sie ueber eine Tabelle weiss,
steht in deren `Table` (siehe `core/backend/database/tables.py`) - vorher trug sie das Wissen
ueber `Recording` an vier Stellen mit sich herum, und damit war der generische
Layer gar nicht generisch.
"""

import re
import uuid
from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q, TextField
from django.db.models.functions import Cast
from django.http import Http404, HttpResponse
from ninja import Body, Router
from ninja.errors import HttpError

from django.db import transaction

from core.backend import registry
from core.backend.registry import TABLES
from core.backend.database import companies, custom_fields, sharing
from core.backend.database.actor import acting_as
from core.backend.database.numbers import number_condition
from core.backend.database.tables import computed_alias, related_paths, resolve
from core.backend.i18n import tr

db = Router()


def table_or_404(name: str):
    """
    Was kein Modul angemeldet hat, existiert fuer den Browser nicht.

    Die Registry wird absichtlich erst *hier* gelesen, im Request - zur
    Importzeit haetten die Module sich noch nicht eingetragen.
    """
    try:
        return TABLES[name]
    except KeyError:
        raise Http404(f"Unbekannte Tabelle {name!r}")


def to_json(value):
    """Rows leave as the browser stored them: ids and times as strings."""
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, models.fields.files.FieldFile):
        return value.name or ""
    return value


def serialize(row, table):
    out = {}
    for column in table.columns:
        if column in table.annotated and hasattr(row, computed_alias(column)):
            # Berechnet je Anfrage (`Table.computed`) - etwa der Status im gewaehlten Unternehmen.
            out[column] = to_json(getattr(row, computed_alias(column)))
            continue
        source = table.column_source.get(column)
        if source:
            # Eine abgeleitete Spalte: der Name auf der Leitung ist ein anderer
            # als am Modell. Leer statt `null`, weil der Browser hier immer
            # einen Pfad erwartet.
            out[column] = to_json(resolve(row, source)) or ""
            continue
        out[column] = to_json(getattr(row, column, None))
    return out


def access_level(table, user) -> str | None:
    """`"write"`, `"read"` oder `None` - was `Table.access` diesem Konto erlaubt; ohne `access` alles."""
    if table.access is None:
        return "write"
    return table.access(user)


def check_access(table, user, *, write: bool = False) -> None:
    """
    Die Gruppen einer Tabelle (`Table.access`, die eigenen Tabellen): ohne Leserecht gibt es sie fuer
    dieses Konto nicht (404 - auch ihr Name verraet nichts), mit Leserecht allein wird Schreiben 403.
    """
    level = access_level(table, user)
    if level is None:
        raise HttpError(404, tr("Diese Tabelle gibt es nicht."))
    if write and level != "write":
        raise HttpError(403, tr("In diese Tabelle darfst du nicht schreiben."))


def base_queryset(table, user, *, write: bool = False, trashed: bool = False):
    """
    Die Zeilen, die dieses Konto erreicht - mit `write` die, die es aendern darf (bei Tabellen mit
    Teilen ein Unterschied: eine Freigabe zum Lesen erlaubt kein Aendern, `database/sharing.py`).

    Ohne den Papierkorb (`Table.trash`, `Model.objects` blendet ihn aus); mit `trashed` **nur** den
    Papierkorb - fuer `/api/trash`, mit denselben Grenzen (Unternehmen, Besitz, Teilen).

    Ohne Leserecht an der Tabelle - `Table.access` oder `Table.read_right` - keine Zeile: so gilt fuer
    jeden Weg, der hier beginnt (Suche ueber alle Module, MCP, Exporte, Widgets, Teilen), dasselbe wie
    fuer `GET /api/db`. Spalten mit eigenem Recht (`Table.read_rights`) kann eine Abfrage nicht
    ausblenden - wer Werte ausgibt, nimmt dafuer `hidden_columns`/`visible`.
    """
    if trashed:
        if not getattr(table, "trash", False):
            return table.model.objects.none()
        queryset = table.model.all_objects.filter(deleted_at__isnull=False)
    else:
        queryset = table.model.objects.all()
    if access_level(table, user) is None:
        # Jeder Weg, der Zeilen sucht (Verweise, Sicherung, MCP), sieht ohne Leserecht nichts.
        return queryset.none()
    if table.read_right:
        from core.backend.registry.rights import rights_of

        if table.read_right not in rights_of(user):
            # Dieselbe Grenze wie `hidden_columns` vor `/api/db` (dort 403) - hier fuer alle anderen Wege.
            return queryset.none()
    if table.shared:
        # Gemeinsame Daten: die Anmeldung ist die ganze Schranke (sie steht vor
        # jedem Endpunkt dieser API), ein Eigentum gibt es nicht.
        pass
    elif table.owned_via:
        queryset = queryset.filter(**{f"{table.owned_via}__user": user})
    elif table.sharable or table.shared_with:
        # Teilen mit Gruppen (Core 1.3.8): eigene Zeilen und die, die eine Gruppe des Kontos freigegeben hat.
        queryset = queryset.filter(sharing.condition(table, user, write=write))
        if table.sharable:
            name = sharing.root_name(table)
            queryset = queryset.select_related("user").annotate(
                **{computed_alias("share_level"): sharing.share_level(user)(name)})
    elif hasattr(table.model, "user"):
        queryset = queryset.filter(user=user)
    if table.fixed:
        queryset = queryset.filter(**table.fixed)
    if table.company_scoped:
        # Je Unternehmen (Core 1.3.5): nur die Unternehmen, die das Konto gerade sieht - auf jedem Weg,
        # der hier beginnt (Lesen, Aendern, Loeschen, Verweise, Rueckverweise, Sicherung, MCP).
        if table.owns_company:
            queryset = queryset.select_related("company")
        queryset = companies.scope(queryset, user, table)
    if table.computed:
        # Berechnete Spalten (Core 1.3.5, Stufe 2): lesen, filtern und sortieren nehmen diesen Wert.
        values = table.compute(user)
        queryset = queryset.annotate(**{computed_alias(c): values[c] for c in table.computed})
    return queryset


#: Hoechstens so viele Zeilen je Abfrage. Grosszuegig, weil die Seiten ganze
#: Tabellen lesen (die faellige Uebung alle Abschnitte), und eine Grenze, die eine
#: Liste still abschneidet, waere schlimmer als keine: dann fehlten Abschnitte,
#: ohne dass es jemand merkt. Wird sie erreicht, antwortet der Server mit einem
#: Satz statt mit einer halben Liste.
MAX_ROWS = 10_000
#: So viele Zeilen aendert oder loescht eine Anfrage hoechstens - ein falscher Filter (`id=neq.x`) oder ein erbeuteter
#: Schluessel traefe sonst eine ganze gemeinsame Tabelle. Mehr in Teilen (Review 8.11.2026).
MAX_WRITE_ROWS = 1_000

#: Was eine Abfrage formt, aber nicht eingrenzt. `user_id` gehoert dazu: das
#: Eigentum filtert ohnehin, ein `user_id=eq.<ich>` waehlt also alle eigenen Zeilen.
# `q` sucht nur beim Lesen (`apply_search`) - Aendern und Loeschen wenden es nicht an, es grenzt dort nichts ein.
NOT_A_FILTER = {"order", "limit", "offset", "select", "count", "user_id", "q"}

#: Was die Abfrage formt; `apply_filters` ueberspringt es.
SHAPING = {"order", "limit", "offset", "select", "count", "q"}


def narrows(params) -> bool:
    """Grenzt diese Anfrage auf bestimmte Zeilen ein - oder traefe sie alle eigenen?"""
    return any(key not in NOT_A_FILTER for key in params)


def one_row_per_user(table) -> bool:
    """
    Ist der Benutzer selbst der Primaerschluessel (`user_settings`)?

    Dann sind „alle eigenen Zeilen" genau eine, und ein Schreiben ohne Filter ist
    keine Gefahr, sondern der gewoehnliche Weg - der Helligkeitsumschalter in der
    Kopfzeile schreibt so.
    """
    pk = table.model._meta.pk
    return getattr(pk, "one_to_one", False) and pk.name == "user"


def refuse_read_only(table, name: str) -> None:
    if table.read_only:
        raise HttpError(405, tr("{name} kann nur gelesen werden.", name=repr(name)))


def refuse_unfiltered(request, table, was: str) -> None:
    if not narrows(request.GET) and not one_row_per_user(table):
        # Ohne Filter traefe es jede eigene Zeile der Tabelle. Das Frontend
        # schreibt nie so; wer es tut, hat sich vertan.
        raise HttpError(400, tr("{was} ohne Filter ist nicht erlaubt - es träfe jede eigene Zeile.", was=was))


#: Vergleich -> Django-Lookup. `eq.null` und `neq.null` werden zu IS (NOT) NULL,
#: weil Django `filter(feld=None)` genau so uebersetzt.
COMPARISONS = {"gt": "gt", "gte": "gte", "lt": "lt", "lte": "lte", "ilike": "icontains"}


def name_of(table) -> str | None:
    """Der Name, unter dem diese `Table` angemeldet ist - fuer die Zusatzfelder, die am Namen haengen."""
    return next((name for name, entry in registry.all_tables().items() if entry is table), None)


def apply_filters(queryset, table, params, name: str | None = None):
    """
    `col=eq.value`, `col=neq.value`, `col=in.(a,b,c)`, `col=gt|gte|lt|lte.value`
    und `col=ilike.text` (Teilstring, ohne Gross/Klein). Mehrere Filter auf
    derselben Spalte gelten alle (`?x=gte.1&x=lte.5`).

    An unknown column is refused rather than ignored: a filter that silently
    does nothing would hand back other people's rows, which is the one
    mistake this layer must not make. Ein unbekannter Operator ebenso.
    """
    for key in params:
        if key in SHAPING:
            continue
        # The client scopes by user itself; we already did, from the session.
        if key == "user_id" and not table.shared:
            continue
        lookup = json_lookup(table, key)
        if lookup:
            for raw in params.getlist(key) if hasattr(params, "getlist") else [params[key]]:
                queryset = apply_filter(queryset, lookup, str(raw), json=True)
            continue
        if key.startswith("x_") and table.customizable:
            # Ein Zusatzfeld (`custom_fields.py`): `EXISTS` auf seine Werte, der Name ist nur ein Wert.
            field = custom_fields.field_named(name or name_of(table), key)
            for raw in params.getlist(key) if hasattr(params, "getlist") else [params[key]]:
                queryset = custom_fields.apply_filter(queryset, field, str(raw))
            continue
        if key not in table.columns:
            raise HttpError(400, tr("Unbekannte Spalte {key}", key=repr(key)))
        if key in table.column_source:
            raise HttpError(400, tr("{key} ist abgeleitet und nicht filterbar", key=repr(key)))

        lookup = computed_alias(key) if key in table.annotated else key
        for raw in params.getlist(key) if hasattr(params, "getlist") else [params[key]]:
            queryset = apply_filter(queryset, lookup, str(raw))
    return queryset


_JSON = models.JSONField()


def json_lookup(table, key: str) -> str | None:
    """
    `data.Zahlstatus` -> `data__Zahlstatus`, wenn `data` freigegeben ist (`Table.json_filter`).

    Der Feldname darf alles enthalten ausser `__` - das ist Djangos Trenner und
    oeffnete sonst den Weg in Beziehungen und Lookups, die niemand freigab.
    """
    column, dot, field = key.partition(".")
    if not dot or column not in table.json_filter:
        return None
    # Ein Name wie `regex` oder `contains` waere kein Schluessel, sondern ein Lookup auf dem
    # ganzen Feld - eine Regex aus der Anfrage liefe dann auf jeder Zeile.
    if not field or "__" in field or _JSON.get_lookup(field):
        raise HttpError(400, tr("Ungültiges Feld {key}", key=repr(key)))
    return f"{column}__{field}"


def json_value(value: str):
    """Zahlen bleiben in JSON Zahlen - `gte.100` vergleicht sonst Text mit Zahl."""
    try:
        return int(value) if re.fullmatch(r"-?\d+", value) else float(value) if re.fullmatch(r"-?\d+\.\d+", value) else value
    except ValueError:
        return value


def apply_filter(queryset, key: str, raw: str, json: bool = False):
    """
    Ein Filter `<operator>.<wert>` auf eine Spalte. Ein Wert, der nicht zur Spalte passt (`eq.abc` auf
    eine UUID, etwa aus einem Link `/tickets?organisation=…`), ist ein 400 - nicht ein Fehler 500
    mit dem Text der Datenbank.
    """
    try:
        return _apply_filter(queryset, key, raw, json)
    except (ValidationError, ValueError, TypeError):
        raise HttpError(400, tr("Ungültiger Wert für {key}", key=repr(key.split("__", 1)[0])))


def _apply_filter(queryset, key: str, raw: str, json: bool = False):
    operator, _, value = raw.partition(".")
    if json and operator in ("eq", "neq") and value in ("null", ""):
        # In einem JSON-Feld heisst leer: der Schluessel fehlt (oder ist null).
        return queryset.filter(**{f"{key}__isnull": operator == "eq"})
    if operator == "eq":
        return queryset.filter(**{key: normalize(value)})
    if operator == "neq":
        return queryset.exclude(**{key: normalize(value)})
    if operator == "in":
        items = [normalize(item) for item in value.strip("()").split(",") if item]
        return queryset.filter(**{f"{key}__in": items})
    if operator in COMPARISONS:
        if value in ("", "null"):
            raise HttpError(400, tr("{operator} braucht einen Wert", operator=repr(operator)))
        if json and operator != "ilike":
            value = json_value(value)
        return queryset.filter(**{f"{key}__{COMPARISONS[operator]}": value})
    raise HttpError(400, tr("Unbekannter Operator {operator}", operator=repr(operator)))


def apply_search(queryset, table, params, name: str | None = None, hidden=frozenset()):
    """`q=<text>`: jede Suchspalte, die den Text enthaelt - ODER-verknuepft. Auch Text-Zusatzfelder und
    Nummern mit Strichen (`database/numbers.py`). Nie in Spalten, die das Konto nicht sehen darf (`hidden`) - sonst
    verriete die Trefferliste ihren Wert (Review 8.11.2026)."""
    text = (params.get("q") or "").strip()
    if not text:
        return queryset
    if not table.search and not table.json_filter:
        raise HttpError(400, tr("Diese Tabelle kennt keine Suche."))
    condition = Q()
    for column in table.search:
        if column.split("__", 1)[0] in hidden:
            continue
        condition |= Q(**{f"{column}__icontains": text})
        # Nummern zeigt die Oberflaeche mit Strichen (`O3305-PR1-T1`) - wer das abtippt, findet `O3305PR1T1`.
        if column == "display_id" or column.endswith("__display_id"):
            dashed = number_condition(column, text, "icontains")
            if dashed is not None:
                condition |= dashed
    for column in table.json_filter:
        if column in hidden:
            continue
        # Das ganze JSON als Text - findet Werte, nicht nur Schluessel, weil
        # die Schluessel der Spiegeltabellen selten das sind, was man sucht.
        alias = f"_text_{column}"
        queryset = queryset.annotate(**{alias: Cast(column, TextField())})
        condition |= Q(**{f"{alias}__icontains": text})
    if table.customizable:
        custom = custom_fields.search_condition(name or name_of(table), text)
        if custom is not None:
            condition |= custom
    # Keine Spalte, in der gesucht werden darf: nichts gefunden - ein leeres Q() trafe sonst jede Zeile.
    return queryset.filter(condition) if condition else queryset.none()


def normalize(value: str):
    if value in ("null", ""):
        return None
    if value == "true":
        return True
    if value == "false":
        return False
    return value


def apply_order(queryset, table, params, name: str | None = None):
    order = params.get("order")
    if not order:
        return queryset
    column, _, direction = order.rpartition(".")
    if direction not in ("asc", "desc"):
        column, direction = order, "asc"
    lookup = json_lookup(table, column)
    if lookup:
        return queryset.order_by(F(lookup).desc(nulls_last=True) if direction == "desc" else F(lookup).asc(nulls_last=True))
    if column.startswith("x_") and table.customizable:
        field = custom_fields.field_named(name or name_of(table), column)
        return custom_fields.apply_order(queryset, field, direction == "desc")
    if column not in table.columns:
        raise HttpError(400, tr("Unbekannte Spalte {column}", column=repr(column)))
    if column in table.column_source:
        # Abgeleitet heisst: kein Feld, nach dem die Datenbank sortieren koennte.
        raise HttpError(400, tr("{column} ist abgeleitet und nicht sortierbar", column=repr(column)))
    if column in table.annotated:
        column = computed_alias(column)
    return queryset.order_by(f"-{column}" if direction == "desc" else column)


def existing_row(table, row: dict, user):
    """
    Die Zeile, die ein vorangegangener Schritt fuer diesen Wert schon angelegt hat.

    Nur fuer Tabellen mit `upsert_on`. Gesucht wird auf dem Modellfeld, nicht
    auf dem Spaltennamen - bei einer abgeleiteten Spalte sind das zwei
    verschiedene Dinge (`storage_path` gegen `file`).
    """
    if not table.upsert_on:
        return None
    value = row.get(table.upsert_on)
    if not value:
        return None

    source = table.column_source.get(table.upsert_on, table.upsert_on)
    field = source.split(".")[0]
    return base_queryset(table, user, write=True).filter(**{field: value}).first()


def model_field(model, column: str):
    """The field behind a column name, `script_id` included."""
    try:
        return model._meta.get_field(column)
    except Exception:
        if column.endswith("_id"):
            try:
                return model._meta.get_field(column[:-3])
            except Exception:
                return None
        return None


def coerce_null(model, column: str, value):
    """
    `null` meant "empty" in the browser, where nothing had a NOT NULL to
    break. Here only fields declared nullable accept it, so an optional
    description arriving as null used to end the request with an integrity
    error a hundred lines deep.

    Text becomes the empty string, anything else is dropped so the model's
    own default applies. Genuinely nullable fields keep their null.
    """
    if value is not None:
        return value, True

    field = model_field(model, column)
    if field is None or field.null:
        return value, True
    if isinstance(field, (models.CharField, models.TextField)):
        return "", True
    return None, False


def shared_model(model) -> bool:
    """Ist dieses Modell unter einem Namen als gemeinsame Tabelle angemeldet?"""
    return any(t.model is model and t.shared for t in registry.all_tables().values())


def company_table(model):
    """Die Tabelle je Unternehmen (`company_scoped`), unter der dieses Modell angemeldet ist - sonst `None`."""
    return next((t for t in registry.all_tables().values() if t.model is model and t.company_scoped), None)


def company_model(model) -> bool:
    """Ist dieses Modell unter einem Namen als Tabelle je Unternehmen angemeldet (`company_scoped`)?"""
    return company_table(model) is not None


def check_reference(model, column: str, value, user) -> None:
    """
    Ein Fremdschluessel darf nur auf eine Zeile zeigen, die der Aufrufer sehen darf.

    Ohne diese Pruefung haengte ein CRM-Eintrag an einem fremden Skript, nur
    weil jemand dessen id kennt - und die gemeinsame Chronik zeigte es dem
    ganzen Team. Gemeinsame Ziele und Ziele ohne `user` (die Konten) sind frei.
    """
    if value in (None, ""):
        return
    field = model_field(model, column)
    if not isinstance(field, models.ForeignKey):
        return
    target = field.related_model
    scoped = company_table(target)
    if scoped is not None and not scoped.limit_companies(
            target.objects.filter(pk=value), companies.visible_ids(user)).exists():
        # Eine Zeile eines anderen Unternehmens gibt es fuer dieses Konto nicht (Core 1.3.5).
        raise HttpError(400, tr("{column} zeigt auf keine eigene Zeile.", column=repr(column)))
    if not hasattr(target, "user") or shared_model(target):
        return
    target_table = sharing.sharing_table(target)
    if target_table is not None:
        # Teilen mit Gruppen (Core 1.3.8): auf eine geteilte Zeile zeigen darf, wer sie sieht - der eigene
        # Lernstand an einem geteilten Abschnitt. Die Elternzeile einer angehaengten Tabelle (der Abschnitt
        # in einem Skript) verlangt dagegen, dass man sie bearbeiten darf.
        source_table = sharing.sharing_table(model)
        # Inhalt, der auf Inhalt zeigt (ein Zweig auf einen Abschnitt), nur auf bearbeitbaren - sonst
        # haengte ein eigener Zweig an einem Abschnitt eines fremden, nur lesbaren Skripts.
        write = column == sharing.parent_column(source_table) or (
            source_table is not None and target_table.shared_with is not None)
        if not target.objects.filter(pk=value).filter(sharing.condition(target_table, user, write=write)).exists():
            raise HttpError(400, tr("{column} zeigt auf keine eigene Zeile.", column=repr(column)))
        return
    if not target.objects.filter(pk=value, user=user).exists():
        raise HttpError(400, tr("{column} zeigt auf keine eigene Zeile.", column=repr(column)))


def missing_write_rights(table, user, row: dict, *, columns=None) -> list[str]:
    """
    Spalten in `row`, die dieses Konto nicht setzen darf (`Table.write_rights`).

    Eine Pruefung fuer alle Wege, die schreiben - `/api/db` und das Einspielen einer Sicherung
    (`platform/backup.py`). Zwei Listen geschuetzter Felder liefen auseinander (Sicherheits-Review
    w3 vom 21.10.2026, F6). `columns`: nur diese Spalten beachten (die API: was sie schreiben darf).
    """
    if not table.write_rights:
        return []
    from core.backend.registry.rights import rights_of

    have = rights_of(user)
    considered = set(columns) if columns is not None else set(table.write_rights)
    return sorted(k for k in row if k in considered and table.write_rights.get(k) not in (None, *have))


def writable_payload(row: dict, table, user):
    """Only the columns the client is allowed to set, and never the owner."""
    allowed = set(table.writable())
    missing = missing_write_rights(table, user, row, columns=allowed)
    if missing:
        raise HttpError(403, tr("Dafür fehlt dir das Recht: {missing}.", missing=', '.join(missing)))

    payload = {}
    for key, value in row.items():
        if key not in allowed:
            continue
        if key == "company_id" and table.company_scoped:
            # Nur eines der Unternehmen, die das Konto gerade sieht - ein fremdes gibt es nicht (404).
            if value not in (None, ""):
                payload[key] = companies.check_company(user, value)
            continue
        coerced, keep = coerce_null(table.model, key, value)
        if keep:
            check_reference(table.model, key, coerced, user)
            payload[key] = coerced
    payload.update(table.fixed)
    if hasattr(table.model, "user"):
        payload["user"] = user
    return payload


def number(params, name: str) -> int | None:
    raw = params.get(name)
    if raw in (None, ""):
        return None
    if not str(raw).isdigit():
        raise HttpError(400, tr("{name} muss eine Zahl sein", name=name))
    return int(raw)


def hidden_columns(table, user, params=None) -> set[str]:
    """Spalten, die dieses Konto nicht sehen darf (`Table.read_rights`) - und die Tabelle selbst."""
    check_access(table, user)
    if not (table.read_right or table.read_rights):
        return set()
    from core.backend.registry.rights import rights_of

    have = rights_of(user)
    if table.read_right and table.read_right not in have:
        raise HttpError(403, tr("Dafür fehlt dir das Recht - ein Administrator vergibt es unter Einstellungen → Organisation → Gruppen und Rechte."))
    hidden = {column for column, right in table.read_rights.items() if right not in have}
    if hidden and params is not None:
        # Auch nicht ueber Filter oder Sortierung - sonst liesse sich der Wert erraten.
        used = {key.split(".", 1)[0] for key in params} | {params.get("order", "").split(".", 1)[0]}
        if used & hidden:
            raise HttpError(403, tr("Nach dieser Spalte darfst du nicht filtern oder sortieren."))
    return hidden


def refuse_too_many(queryset, action: str) -> None:
    """400, wenn eine Anfrage mehr als `MAX_WRITE_ROWS` Zeilen aendern oder loeschen wuerde."""
    if queryset[:MAX_WRITE_ROWS + 1].count() > MAX_WRITE_ROWS:
        raise HttpError(400, tr("{action}: höchstens {count} Zeilen auf einmal - bitte den Filter enger fassen.",
                                action=action, count=MAX_WRITE_ROWS))


def writable_table(table, user) -> bool:
    """
    Darf dieses Konto in die Tabelle schreiben - nicht `read_only`, `Table.access` gibt `write`, und das
    Leserecht (`Table.read_right`) fehlt nicht? Eine Pruefung fuer jeden Weg, der Zeilen zurueckholt
    oder schreibt, ohne `/api/db` zu nehmen: den Papierkorb (`records_api.py`) und das Einspielen einer
    Sicherung (`platform/backup.py`, `untrash`).
    """
    if table.read_only or access_level(table, user) != "write":
        return False
    try:
        hidden_columns(table, user)
    except HttpError:
        return False
    return True


def visible(row: dict, hidden: set[str]) -> dict:
    return {key: (None if key in hidden else value) for key, value in row.items()} if hidden else row


@db.get("/{table_name}")
def list_rows(request, response: HttpResponse, table_name: str):
    table = table_or_404(table_name)
    hidden = hidden_columns(table, request.user, request.GET)
    queryset = apply_filters(base_queryset(table, request.user), table, request.GET, table_name)
    queryset = apply_search(queryset, table, request.GET, table_name, hidden)
    queryset = apply_order(queryset, table, request.GET, table_name)

    if request.GET.get("count") == "exact":
        response["X-Total-Count"] = str(queryset.count())

    related = related_paths(table)
    if related:
        # Spalten aus verknuepften Zeilen (`column_source`, „organization.name“) in einer Abfrage statt einer
        # je Zeile (500 Kontakte: 510 Abfragen, Leistungstest Core 1.3.8). Dieselben Werte wie `resolve`.
        queryset = queryset.select_related(*related)

    offset = number(request.GET, "offset") or 0
    limit = number(request.GET, "limit")
    if limit is not None:
        return out(table_name, table, queryset[offset : offset + min(limit, MAX_ROWS)], hidden)

    rows = list(queryset[offset : offset + MAX_ROWS + 1])
    if len(rows) > MAX_ROWS:
        raise HttpError(
            400,
            tr("Mehr als {max} Zeilen in {table} - die Abfrage braucht einen Filter oder ein limit.",
               max=MAX_ROWS, table=repr(table_name)),
        )
    return out(table_name, table, rows, hidden)


def prefetch_related(rows: list, related: list[str]) -> None:
    """
    `prefetch_related_objects` fuer frisch angelegte oder geaenderte Zeilen. Dort steht ein Fremdschluessel
    noch so, wie der Browser ihn schickte (die uuid als Text) - vor dem Buendeln in den Typ des Felds
    gebracht, sonst faende Django die geladene Zeile nicht wieder (und die Spalte bliebe leer).
    """
    model = type(rows[0])
    for name in {path.split("__", 1)[0] for path in related}:
        field = model._meta.get_field(name)
        for row in rows:
            value = getattr(row, field.attname, None)
            if value is not None and not field.is_cached(row):
                setattr(row, field.attname, field.target_field.to_python(value))
    models.prefetch_related_objects(rows, *related)


def out(table_name: str, table, rows, hidden: set[str]) -> list[dict]:
    """Die Zeilen fuer den Browser - mit den Zusatzfeldern (`x_…`), wenn die Tabelle welche erlaubt."""
    rows = list(rows)
    related = related_paths(table)
    if related and rows and isinstance(rows[0], models.Model):
        # Auch fuer Wege ohne `select_related` (Anlegen, Aendern, Papierkorb, MCP): eine Abfrage je
        # Verknuepfung statt je Zeile; was schon geladen ist, laedt Django nicht noch einmal.
        prefetch_related(rows, related)
    serialized = [serialize(row, table) for row in rows]
    if table.customizable:
        serialized = custom_fields.attach(table_name, serialized)
    return [visible(row, hidden) for row in serialized]


@db.post("/{table_name}")
def create_rows(request, table_name: str, body: list[dict] | dict = Body(...)):
    table = table_or_404(table_name)
    refuse_read_only(table, table_name)
    # Leserechte vor dem Schreiben - wer die Tabelle nicht lesen darf, schreibt auch nicht hinein.
    hidden = hidden_columns(table, request.user, request.GET)
    check_access(table, request.user, write=True)
    rows = body if isinstance(body, list) else [body]
    with transaction.atomic(), acting_as(request.user):
        created = create_each(table, rows, request.user, table_name)
    if table.sharable:
        # Mit `share_level` aus der Annotation - in der Reihenfolge des Anlegens.
        fresh = {row.pk: row for row in base_queryset(table, request.user).filter(pk__in=[r.pk for r in created])}
        created = [fresh.get(row.pk, row) for row in created]
    return out(table_name, table, created, hidden)


def create_each(table, rows, user, table_name: str | None = None):
    """
    Zeilen anlegen - samt Zusatzfeldern (`x_…`), die vorher **alle** geprueft werden: ein
    falscher Wert in der dritten Zeile soll keine zwei angelegten zuruecklassen.
    """
    custom: list = []
    rules = None
    if table.customizable:
        name = table_name or name_of(table)
        fields = custom_fields.fields_for(name)
        rules = custom_fields.Rules(name, fields)
        split_rows = []
        for row in rows:
            row, extra = custom_fields.split(row)
            split_rows.append(row)
            # Eine Zeile, die es schon gibt (`upsert_on`), wird geaendert, nicht angelegt.
            creating = existing_row(table, row, user) is None
            custom.append(custom_fields.clean(name, extra, user, creating=creating, fields=fields))
        rows = split_rows
    created = []
    for index, row in enumerate(rows):
        create_row(table, row, user, created)
        if rules is not None:
            # Nach dem Speichern: berechnete Felder, „Pflicht wenn“, Pruefungen - mit der ganzen Zeile.
            custom_fields.finish(name, created[-1], custom[index], creating=custom[index].creating, rules=rules)
    return created


def create_row(table, row, user, created):
    """Eine Zeile anlegen (oder die vorhandene mit `upsert_on` aendern) und an `created` haengen."""
    # The browser uploads the take first and writes its metadata row
    # afterwards - two steps that were two tables in the old storage and
    # are one row here. Without this the second step would make a second
    # recording out of a file that already has one.
    existing = existing_row(table, row, user)
    if existing is not None:
        for key, value in writable_payload(row, table, user).items():
            if key == "user":
                continue
            setattr(existing, key, value)
        existing.save()
        created.append(existing)
        return

    payload = writable_payload(row, table, user)
    if table.shared_with:
        # In einer geteilten Elternzeile angelegt: die Zeile gehoert deren Besitzer (`sharing.py`).
        payload["user"] = sharing.owner_for_new(table, payload, user)
    if table.owns_company and "company_id" not in payload:
        # Das gewaehlte Unternehmen, unter „Alle“ das Haupt-Unternehmen des Kontos. Eine Tabelle, die
        # ihrem Elternteil folgt (nur `company_filter`), traegt keines.
        payload["company_id"] = companies.creation_company(user).pk
    # The browser hands out its own uuid so it can reference the row
    # before the round trip returns; honour it when it is one.
    if "id" in row and hasattr(table.model, "id"):
        try:
            payload["id"] = uuid.UUID(str(row["id"]))
        except (ValueError, TypeError):
            pass
    created.append(table.model.objects.create(**payload))


@db.patch("/{table_name}")
def update_rows(request, table_name: str, body: dict = Body(...)):
    table = table_or_404(table_name)
    check_access(table, request.user)
    refuse_read_only(table, table_name)
    refuse_unfiltered(request, table, tr("Ändern"))
    # Vor dem Filtern: sonst liesse sich eine versteckte Spalte ueber `?spalte=gte.…` erraten
    # (die Antwort nennt die Zeilen, die passen) - Sicherheits-Review 21.10.2026.
    hidden = hidden_columns(table, request.user, request.GET)
    check_access(table, request.user, write=True)
    queryset = apply_filters(base_queryset(table, request.user, write=True), table, request.GET, table_name)

    body, extra = custom_fields.split(body) if table.customizable else (body, {})
    cleaned = custom_fields.clean(table_name, extra, request.user, creating=False) if table.customizable else {}
    rules = custom_fields.Rules(table_name) if table.customizable else None
    payload = writable_payload(body, table, request.user)
    payload.pop("user", None)  # ownership is not transferable

    refuse_too_many(queryset, tr("Ändern"))
    updated = list(queryset)
    with transaction.atomic(), acting_as(request.user):
        for row in updated:
            # Was das Modul selbst schreibt (`Table.on_update`, etwa den Status je Unternehmen), nimmt es heraus.
            values = table.on_update(row, dict(payload), request.user) if table.on_update else payload
            for key, value in values.items():
                setattr(row, key, value)
            row.save()
            if rules is not None:
                custom_fields.finish(table_name, row, cleaned, creating=False, rules=rules)

    if table.annotated:
        # Die berechneten Spalten nach dem Schreiben neu - die geladenen zeigen noch den alten Stand.
        updated = list(base_queryset(table, request.user).filter(pk__in=[row.pk for row in updated]))
    return out(table_name, table, updated, hidden)


@db.delete("/{table_name}")
def delete_rows(request, table_name: str):
    table = table_or_404(table_name)
    check_access(table, request.user)
    refuse_read_only(table, table_name)
    refuse_unfiltered(request, table, tr("Löschen"))
    hidden_columns(table, request.user, request.GET)  # wie beim Aendern: nicht nach Verstecktem filtern
    check_access(table, request.user, write=True)
    queryset = apply_filters(base_queryset(table, request.user, write=True), table, request.GET, table_name)
    if table.sharable:
        # Eine geteilte Zeile loescht nur ihr Besitzer - bearbeiten heisst nicht wegnehmen.
        queryset = queryset.filter(user=request.user)
    refuse_too_many(queryset, tr("Löschen"))
    with acting_as(request.user):
        count, _ = queryset.delete()
    return {"deleted": count}
