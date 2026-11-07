"""
Der Draht zu Frappe fuer diese Erweiterung - ueber den Client des Moduls Frappe (`public/`).

Was der Client nicht hat, steht hier: die Meta-Daten der Instanz (DocTypes, Felder, Apps je
Modul), kurz zwischengespeichert - die Oberflaeche fragt sie bei jedem Formular.
"""

from __future__ import annotations

import hashlib

from django.core.cache import cache

from core.backend.i18n import tr
from modules.automationen.public import ProviderError
from modules.frappe.public import FrappeClient, FrappeError, NotConfigured, frappe_client

MODULE = "automationen.frappe"
#: Meta-Daten aendern sich selten; die Liste der Automationen laut Auftrag 60 Sekunden.
META_TTL = 600
LIST_TTL = 60
#: Feldtypen, die als Text oder Zahl ankommen - keine Tabellen, Anhaenge oder HTML-Bloecke.
SIMPLE_TYPES = frozenset({
    "Data", "Int", "Float", "Currency", "Check", "Select", "Link", "Dynamic Link", "Date", "Datetime", "Time",
    "Duration", "Percent", "Rating", "Small Text", "Text", "Long Text", "Phone", "Autocomplete", "Color", "Read Only",
    "Barcode", "Password", "JSON",
})
#: Was jedes Dokument hat - steht immer vorn.
STANDARD_FIELDS = ("name", "doctype", "docstatus", "owner", "modified")
MAX_FIELDS = 80


def client() -> FrappeClient:
    try:
        return frappe_client(purpose=MODULE)
    except NotConfigured as error:
        raise ProviderError(str(error)) from error


def _key(api: FrappeClient, what: str) -> str:
    """Instanz und Inhalt als Pruefsumme - DocTypes haben Leerzeichen, die kein Cache-Backend mag."""
    return f"{MODULE}:" + hashlib.sha256(f"{api.base}|{what}".encode()).hexdigest()


def forget(api: FrappeClient, what: str) -> None:
    cache.delete(_key(api, what))


def cached(api: FrappeClient, what: str, ttl: int, load):
    key = _key(api, what)
    found = cache.get(key)
    if found is None:
        found = load()
        cache.set(key, found, ttl)
    return found


def doctypes(api: FrappeClient) -> list[dict]:
    """Die DocTypes der Instanz, die ein eigenes Dokument sind: `[{name, module, is_submittable}]`."""
    def load():
        rows = api.list("DocType", fields=("name", "module", "is_submittable"),
                        filters=[["istable", "=", 0], ["issingle", "=", 0]], order_by="name asc")
        return [{"name": str(r.get("name") or ""), "module": str(r.get("module") or ""),
                 "is_submittable": bool(r.get("is_submittable"))} for r in rows if r.get("name")]
    return cached(api, "doctypes", META_TTL, load)


def apps_by_module(api: FrappeClient) -> dict[str, str]:
    """Frappe-Modul (`Accounts`) → App (`erpnext`) - aus den Module Defs."""
    def load():
        try:
            rows = api.list("Module Def", fields=("name", "app_name"))
        except FrappeError:
            return {}
        return {str(r.get("name")): str(r.get("app_name") or "") for r in rows if r.get("name")}
    return cached(api, "apps", META_TTL, load)


def app_of(api: FrappeClient, doctype: str) -> str:
    module = next((d["module"] for d in doctypes(api) if d["name"] == doctype), "")
    return apps_by_module(api).get(module, "") if module else ""


def fields(api: FrappeClient, doctype: str) -> list[dict]:
    """Die einfachen Felder eines DocType: `[{fieldname, label, fieldtype, options, reqd}]` - fuer Webhooks und Formulare."""
    def load():
        meta = api.get("DocType", doctype, missing_ok=True)
        if not meta:
            raise ProviderError(tr("Den DocType {doctype} gibt es in Frappe nicht.", doctype=repr(doctype)))
        out = []
        for row in meta.get("fields") or []:
            if not isinstance(row, dict) or row.get("fieldtype") not in SIMPLE_TYPES or not row.get("fieldname"):
                continue
            out.append({"fieldname": str(row["fieldname"]), "label": str(row.get("label") or row["fieldname"]),
                        "fieldtype": str(row["fieldtype"]), "options": str(row.get("options") or "")[:200],
                        "reqd": bool(row.get("reqd"))})
        return out[:MAX_FIELDS]
    return cached(api, f"fields:{doctype}", META_TTL, load)


def is_submittable(api: FrappeClient, doctype: str) -> bool | None:
    return next((d["is_submittable"] for d in doctypes(api) if d["name"] == doctype), None)
