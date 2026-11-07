"""
Zusatzfelder verwalten - `/api/custom-fields` (Core 1.3.4, Einstellungen → Zusatzfelder).

- **Lesen** darf jedes Konto, aber nur die Felder der Tabellen, die es selbst lesen darf (Modul
  an, fuer seine Gruppen frei, `read_right`) - dieselbe Pruefung wie vor `/api/db`.
- **Anlegen, aendern, ordnen, loeschen, Anpassungspaket einspielen** nur Administratoren. Ein Feld
  zu loeschen, an dem schon Werte haengen, vernichtet Daten: dafuer eine frische Anmeldung.
- **Ruhende Felder** (`custom_fields.resting_fields`): haengen Felder an einer Tabelle, die kein
  Modul mehr als anpassbar meldet (Modul aus oder entfernt), nennt die Liste sie Admins unter
  `resting`. Loeschen geht wie bei jedem Feld.
- **Nur mit Sitzung** (`SESSION_ONLY` in `access.py`): ein erbeuteter Schluessel baut keine
  Felder um. Werte lesen und schreiben Programme ueber `/api/db` und MCP, wie jede Spalte.

- **Rueckverweise** (`GET /backlinks?table=…&id=…`): welche Zeilen ueber ein Verweis-Feld auf eine
  Zeile zeigen - nur aus Tabellen und Zeilen, die das Konto lesen darf, je Feld begrenzt.
- **Regeln ohne Code** (Stufe 3): je Feld `rules` (`required_if`, `visible_if`, `formula`), je
  Tabelle Pruefungen beim Speichern (`PUT /checks/{table}`) - nur Admins, geprueft in
  `database/custom_rules.py` (Bedingungen als Daten, Ausdruck mit eigenem Parser, nie `eval`).

Was ein Feld ist und wie es geprueft wird, steht in `database/custom_fields.py` - fuer jeden Weg
dieselbe Pruefung (Oberflaeche, Anpassungspaket, Sicherung).
"""

import uuid

from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database import custom_fields
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry import TABLE_OWNERS

from .models import CustomCheck, CustomField, CustomFieldValue

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Zusatzfelder ändert nur ein Administrator."))


def field_or_404(field_id: str) -> CustomField:
    try:
        pk = uuid.UUID(str(field_id))
    except ValueError:
        raise HttpError(404, tr("Dieses Zusatzfeld gibt es nicht."))
    field = CustomField.objects.filter(pk=pk).first()
    if field is None:
        raise HttpError(404, tr("Dieses Zusatzfeld gibt es nicht."))
    return field


def table_entry(name: str, fields, checks=()) -> dict:
    from core.backend.database import custom_tables

    table = custom_fields.customizable(name)
    custom = custom_tables.is_custom(name)
    return {
        "name": name,
        "module": TABLE_OWNERS.get(name) or "core",
        # Eine eigene Tabelle (Stufe 4) heisst, wie der Admin sie nannte - in der Sprache der Anfrage.
        "label": (custom_tables.localized(name) or table.label) if custom else table.label,
        "custom": custom,
        "label_columns": list(table.label_columns),
        # Die Seite einer Zeile (`/crm/organisation/{id}`) - meldet das Modul; ein Verweis wird zum Link.
        "row_href": table.row_href,
        # Eingebaute Spalten, die Regeln lesen duerfen (`Table.rule_columns`), und die Pruefungen.
        "columns": custom_fields.rule_columns(name),
        "checks": [custom_fields.describe_check(c) for c in checks],
        "fields": [custom_fields.describe(f) for f in fields],
    }


@router.get("")
def list_fields(request, table: str = ""):
    """Je anpassbarer Tabelle, die dieses Konto lesen darf, ihre Felder - oder nur die eine (`?table=`)."""
    names = [table] if table else custom_fields.customizable_names()
    if table and (custom_fields.customizable(table) is None or not custom_fields.readable(table, request.user)):
        raise HttpError(404, tr("Diese Tabelle hat keine Zusatzfelder."))
    readable = [name for name in names if custom_fields.readable(name, request.user)]
    by_table: dict[str, list] = {name: [] for name in readable}
    for field in CustomField.objects.filter(table__in=readable).order_by("position", "name"):
        by_table[field.table].append(field)
    checks: dict[str, list] = {name: [] for name in readable}
    for check in CustomCheck.objects.filter(table__in=readable).order_by("position"):
        checks[check.table].append(check)
    out = {"tables": [table_entry(name, by_table[name], checks[name]) for name in readable]}
    if request.user.is_staff and not table:
        # Felder an Tabellen, die gerade kein Modul als anpassbar meldet - sie ruhen (nur Admins sehen sie).
        out["resting"] = custom_fields.resting_fields()
    return out


def saved(action):
    """Eine Regel des Felds (`DataRuleError`) als 400 mit ihrem Satz."""
    try:
        with transaction.atomic():
            return action()
    except DataRuleError as exc:
        raise HttpError(400, str(exc))


@router.post("")
def create_field(request, body: dict = Body(...)):
    require_admin(request)
    field = saved(lambda: custom_fields.save_definition(body))
    return custom_fields.describe(field)


@router.post("/order")
def reorder(request, body: dict = Body(...)):
    """Die Reihenfolge einer Tabelle: `{"table": …, "ids": [...]}` - alle Felder, jedes einmal."""
    require_admin(request)
    name, ids = body.get("table"), body.get("ids")
    if not isinstance(name, str) or not isinstance(ids, list):
        raise HttpError(400, tr("Erwartet werden table und ids."))
    fields = {str(f.id): f for f in CustomField.objects.filter(table=name)}
    if sorted(map(str, ids)) != sorted(fields):
        raise HttpError(400, tr("Die Reihenfolge muss jedes Feld der Tabelle genau einmal nennen."))
    with transaction.atomic():
        for position, field_id in enumerate(ids):
            field = fields[str(field_id)]
            if field.position != position:
                field.position = position
                field.save(update_fields=["position", "updated_at"])
    return {"ok": True}


@router.post("/import")
def import_package(request, body: dict = Body(...)):
    """
    Ein Anpassungspaket (YAML, im Browser gelesen) einspielen - nur die Definitionen, nie Werte.
    Neue Felder kommen hinzu, vorhandene (gleiche Tabelle und Name) werden geaendert; geloescht
    wird nichts. Erst alles pruefen, dann schreiben.
    """
    require_admin(request)
    try:
        return custom_fields.import_definitions(body.get("fields"), body.get("checks"), body.get("views"))
    except DataRuleError as exc:
        raise HttpError(400, str(exc))


@router.put("/checks/{table}")
def save_checks(request, table: str, body: dict = Body(...)):
    """Die Pruefungen beim Speichern einer Tabelle ersetzen: `{"checks": [{condition, message_de, message_en}]}`."""
    require_admin(request)
    if custom_fields.customizable(table) is None or not custom_fields.readable(table, request.user):
        raise HttpError(404, tr("Diese Tabelle hat keine Zusatzfelder."))
    checks = saved(lambda: custom_fields.save_checks(table, body.get("checks")))
    return {"checks": [custom_fields.describe_check(c) for c in checks]}


@router.get("/backlinks")
def list_backlinks(request, table: str = "", id: str = ""):
    """
    Wer zeigt hierher? Die Verweis-Zusatzfelder mit Ziel `table` und die Zeilen, die auf `id` zeigen
    (`custom_fields.backlinks`). Die Zeile selbst muss das Konto sehen duerfen - wie ueber `/api/db`;
    sonst 404, damit sich ueber Rueckverweise keine fremde Kennung erraten laesst.
    """
    from core.backend.database.db_api import base_queryset

    found = custom_fields.customizable(table) if table else None
    if found is None or not custom_fields.readable(table, request.user):
        raise HttpError(404, tr("Diese Tabelle hat keine Zusatzfelder."))
    try:
        pk = uuid.UUID(str(id))
    except ValueError:
        raise HttpError(404, tr("Diesen Datensatz gibt es nicht."))
    if not base_queryset(found, request.user).filter(pk=pk).exists():
        raise HttpError(404, tr("Diesen Datensatz gibt es nicht."))
    return {"groups": custom_fields.backlinks(table, pk, request.user), "limit": custom_fields.BACKLINK_LIMIT}


# Nach `/order` und `/import`: sonst faengt `/{field_id}` deren Adressen ab (405).
@router.patch("/{field_id}")
def update_field(request, field_id: str, body: dict = Body(...)):
    require_admin(request)
    field = field_or_404(field_id)
    field = saved(lambda: custom_fields.save_definition(body, existing=field))
    return custom_fields.describe(field)


@router.delete("/{field_id}")
def delete_field(request, field_id: str):
    """Ein Feld samt seinen Werten loeschen - mit Werten nur frisch angemeldet."""
    require_admin(request)
    field = field_or_404(field_id)
    count = CustomFieldValue.objects.filter(field=field).count()
    if count:
        require_recent_login(request)
    field.delete()
    return {"deleted": True, "values": count}
