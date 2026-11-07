"""
Was in Frappe selbst automatisch laeuft - als `External` fuer die Liste der Automationen.

Sechs DocTypes, jeder mit seinem eigenen Schalter: `Notification` (`enabled`), `Assignment Rule`,
`Auto Repeat` und `Server Script` (`disabled`), `Workflow` (`is_active`), `Scheduled Job Type`
(`stopped`). Geschaltet wird ueber den Satz selbst (`PUT /api/resource/<DocType>/<name>`, das ist
`frappe.client.set_value`); Workflows und Server-Skripte zeigt die Liste nur - sie tragen Logik,
die man in Frappe liest, bevor man sie anfasst. Geprueft gegen Frappe 16.53 (26.10.2026).
"""

from __future__ import annotations

from core.backend.i18n import tr
from modules.automationen.public import External, ProviderError
from modules.frappe.public import FrappeError, NotFound, Rejected

from . import frappe_api

SEP = "|"


class Kind:
    def __init__(self, doctype: str, key: str, fields: tuple[str, ...], on: tuple[str, int], *, switchable: bool,
                 subject: str = "", title: str = "", last_run: str = ""):
        self.doctype, self.key, self.fields, self.on = doctype, key, fields, on
        self.switchable, self.subject, self.title, self.last_run = switchable, subject, title, last_run

    def enabled(self, row: dict) -> bool:
        field, value = self.on
        return int(row.get(field) or 0) == value


KINDS: dict[str, Kind] = {k.doctype: k for k in (
    Kind("Notification", "notification", ("name", "enabled", "document_type", "channel", "event", "datetime_last_run"),
         ("enabled", 1), switchable=True, subject="document_type", last_run="datetime_last_run"),
    Kind("Assignment Rule", "assignment_rule", ("name", "disabled", "document_type", "rule", "priority"),
         ("disabled", 0), switchable=True, subject="document_type"),
    Kind("Auto Repeat", "auto_repeat",
         ("name", "disabled", "reference_doctype", "reference_document", "frequency", "next_schedule_date", "status"),
         ("disabled", 0), switchable=True, subject="reference_doctype"),
    Kind("Workflow", "workflow", ("name", "workflow_name", "document_type", "is_active"), ("is_active", 1),
         switchable=False, subject="document_type", title="workflow_name"),
    Kind("Server Script", "server_script",
         ("name", "disabled", "script_type", "reference_doctype", "doctype_event", "event_frequency"),
         ("disabled", 0), switchable=False, subject="reference_doctype"),
    Kind("Scheduled Job Type", "scheduled_job",
         ("name", "stopped", "method", "frequency", "cron_format", "last_execution", "server_script"),
         ("stopped", 0), switchable=True, title="method", last_run="last_execution"),
)}
LIMIT = 500


def _detail(kind: Kind, row: dict) -> str:
    parts = {
        "Notification": (row.get("channel"), row.get("event")),
        "Assignment Rule": (row.get("rule"),),
        "Auto Repeat": (row.get("frequency"), row.get("reference_document")),
        "Server Script": (row.get("script_type"), row.get("doctype_event") or row.get("event_frequency")),
        "Scheduled Job Type": (row.get("frequency"), row.get("cron_format")),
    }.get(kind.doctype, ())
    return " · ".join(str(p) for p in parts if p)


def _app(api, kind: Kind, row: dict) -> str:
    if kind.doctype == "Scheduled Job Type":
        method = str(row.get("method") or "")
        return method.split(".", 1)[0] if "." in method else ""
    subject = str(row.get(kind.subject) or "") if kind.subject else ""
    return frappe_api.app_of(api, subject) if subject else ""


def _rows(api) -> list[tuple[Kind, dict]]:
    def load():
        found = []
        for kind in KINDS.values():
            try:
                rows = api.list(kind.doctype, fields=kind.fields, limit=LIMIT, order_by="modified desc")
            except (NotFound, Rejected):
                continue  # diese Instanz hat den DocType nicht
            found.extend((kind.doctype, row) for row in rows)
        return found
    return [(KINDS[doctype], row) for doctype, row in frappe_api.cached(api, "automations", frappe_api.LIST_TTL, load)]


def external() -> list[External]:
    api = frappe_api.client()
    try:
        rows = _rows(api)
    except FrappeError as error:
        raise ProviderError(str(error)) from error
    out = []
    for kind, row in rows:
        name = str(row.get("name") or "")
        subject = str(row.get(kind.subject) or "") if kind.subject else ""
        out.append(External(
            id=f"{kind.doctype}{SEP}{name}", name=str(row.get(kind.title) or name) if kind.title else name,
            kind=f"automationen.frappe.kind.{kind.key}", enabled=kind.enabled(row), switchable=kind.switchable,
            subject=subject, app=_app(api, kind, row), url=api.url(kind.doctype, name), detail=_detail(kind, row),
            last_run_at=str(row.get(kind.last_run) or "") if kind.last_run else "",
        ))
    return out


def set_enabled(item_id: str, enabled: bool) -> None:
    doctype, _, name = item_id.partition(SEP)
    kind = KINDS.get(doctype)
    if kind is None or not name:
        raise ProviderError(tr("Diese Automation kennt Frappe nicht."))
    if not kind.switchable:
        raise ProviderError(tr("{doctype} schaltet man in Frappe selbst.", doctype=doctype))
    field, on_value = kind.on
    api = frappe_api.client()
    try:
        api.update(doctype, name, {field: on_value if enabled else 1 - on_value})
    except FrappeError as error:
        raise ProviderError(str(error)) from error
    frappe_api.forget(api, "automations")
