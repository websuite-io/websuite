"""
Export einer Liste als CSV oder Excel (Core 1.3.8) - `GET /api/export/<tabelle>?format=csv|xlsx`.

Der Rueckweg zum Import: die Datentabelle schickt dieselbe Abfrage wie fuer die Liste (Filter, Suche,
Sortierung im Dialekt von `/api/db`), dazu `format`, `columns` (Spalten, mit Komma) und `labels`
(ihre Ueberschriften als JSON-Liste, sonst die Spaltennamen). Die Zeilen sind genau die, die
`/api/db` diesem Konto zeigt - `base_queryset`, Leserechte je Spalte, Zusatzfelder.

**Nur mit dem Recht „Daten exportieren“** (`require_export`): eine Datei, die der Server erzeugt,
ist kein Blick auf eine Liste mehr (`exports.py`). Jeder Export steht im Ereignisspeicher
(`log_export`, nur Zahlen). Hoechstens `MAX_ROWS` Zeilen.
"""

from __future__ import annotations

import json
import re

from django.http import HttpResponse
from ninja import Router
from ninja.errors import HttpError

from core.backend.database.tables import related_paths
from core.backend.i18n import tr

from . import tabular
from .exports import log_export, require_export

router = Router()

MAX_ROWS = 50_000
OWN = {"format", "columns", "labels", "filename"}
FILENAME = re.compile(r"[^A-Za-z0-9_.-]+")


@router.get("/{table_name}")
def export_list(request, table_name: str):
    from core.backend.database import db_api

    require_export(request)
    fmt = request.GET.get("format") or "csv"
    if fmt not in ("csv", "xlsx"):
        raise HttpError(400, tr("Nur CSV oder Excel (xlsx)."))
    table = db_api.table_or_404(table_name)
    # Die Tabelle eines abgeschalteten oder nicht freigegebenen Moduls gibt es fuer dieses Konto nicht -
    # wie an der Tuer (`module_gate`), hier noch einmal am Endpunkt.
    from core.backend.registry import TABLE_OWNERS

    from .module_gate import module_usable

    if not module_usable(request.user, TABLE_OWNERS.get(table_name)):
        raise HttpError(404, tr("Diese Tabelle gibt es nicht."))
    params = request.GET.copy()
    for key in OWN:
        params.pop(key, None)
    for key in ("limit", "offset", "count"):
        params.pop(key, None)
    hidden = db_api.hidden_columns(table, request.user, params)
    queryset = db_api.apply_filters(db_api.base_queryset(table, request.user), table, params, table_name)
    queryset = db_api.apply_search(queryset, table, params, table_name, hidden)
    queryset = db_api.apply_order(queryset, table, params, table_name)
    related = related_paths(table)
    if related:
        # Spalten aus verknuepften Zeilen (`column_source`, „organization.name“) in einer Abfrage statt einer
        # je Zeile - bei 50 000 Zeilen der Unterschied zwischen Sekunden und Minuten (Leistungstest, Core 1.3.8).
        queryset = queryset.select_related(*related)

    # Zu viele Zeilen erst gar nicht laden: eine Zeile hinter der Grenze genuegt als Antwort
    # (vorher lud der Export 50 001 Zeilen, um dann abzulehnen - Leistungstest, Core 1.3.8).
    if queryset[MAX_ROWS : MAX_ROWS + 1].exists():
        raise HttpError(400, tr("Mehr als {max} Zeilen - bitte die Liste weiter filtern.", max=MAX_ROWS))
    rows = list(queryset[:MAX_ROWS])
    if len(rows) > MAX_ROWS:
        raise HttpError(400, tr("Mehr als {max} Zeilen - bitte die Liste weiter filtern.", max=MAX_ROWS))
    data = db_api.out(table_name, table, rows, hidden)

    known = list(table.columns) + sorted({k for row in data for k in row if k.startswith("x_")})
    wanted = [c.strip() for c in (request.GET.get("columns") or "").split(",") if c.strip()]
    columns = wanted or [c for c in known if c not in hidden]
    unknown = [c for c in columns if c not in known and not c.startswith("x_")]
    if unknown:
        raise HttpError(400, tr("Unbekannte Spalte {key}", key=repr(unknown[0])))
    try:
        labels = json.loads(request.GET.get("labels") or "null")
    except ValueError:
        labels = None
    if not (isinstance(labels, list) and len(labels) == len(columns) and all(isinstance(x, str) for x in labels)):
        labels = columns
    labels = [str(x)[:120] for x in labels]
    body_rows = [[row.get(c) for c in columns] for row in data]

    name = FILENAME.sub("-", request.GET.get("filename") or table_name).strip("-.")[:60] or "export"
    if fmt == "xlsx":
        content = tabular.write_xlsx(labels, body_rows)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = tabular.write_csv(labels, body_rows)
        mime = "text/csv; charset=utf-8"
    log_export(request.user, f"list.{fmt}", tables={table_name: len(body_rows)})
    response = HttpResponse(content, content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="{name}.{fmt}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store"
    return response
