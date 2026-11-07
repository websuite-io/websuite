"""
Der Draht zu Frappe CRM - REST von Frappe unter `/api/resource/<DocType>` und `/api/method/…`.

Geprueft gegen Frappe CRM 1.88 auf Frappe 16 (20.10.2026):

- *CRM Organization*: Name = `organization_name` (eindeutig), `website`.
- *Contact*: `first_name`, `last_name`, `designation`, `company_name` (die Organisation),
  `email_ids` und `phone_nos` als Tabellen.
- *CRM Deal*: `organization`, `status` (Link auf *CRM Deal Status* mit `type` Open, Ongoing,
  On Hold, Won, Lost), `contacts` (Tabelle *CRM Contacts*), bei `type` Lost Pflicht: `lost_reason`
  (Link auf *CRM Lost Reason*). Name nach Nummernkreis (`CRM-DEAL-2026-00001`).

Angemeldet wird mit `Authorization: token <api_key>:<api_secret>`.
"""

from __future__ import annotations

import json
from urllib.parse import quote

from core.backend.outbound import OutboundError, request
from core.backend.i18n import tr

PAGE = 200


class FrappeCrmError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann."""


class Rejected(FrappeCrmError):
    """Frappe lehnt den Satz ab (Pruefung, 400/417) - am Satz liegt es, nicht an der Verbindung."""


class Duplicate(Rejected):
    """Den Namen gibt es drueben schon."""


class FrappeCrm:
    def __init__(self, url: str, api_key: str, api_secret: str, public_url: str = ""):
        self.base = url.strip().rstrip("/")
        self.public = (public_url or url).strip().rstrip("/")
        if not api_key or not api_secret:
            raise FrappeCrmError(tr("API-Schlüssel oder Geheimnis fehlt in der Verbindung."))
        self.headers = {"Authorization": f"token {api_key}:{api_secret}", "Accept": "application/json"}

    @classmethod
    def for_connection(cls, connection) -> "FrappeCrm":
        options = connection.options or {}
        return cls(connection.url, str(options.get("api_key") or ""), connection.secret or "",
                   str(options.get("public_url") or ""))

    def _call(self, method: str, path: str, *, params=None, body=None, missing_ok: bool = False):
        try:
            response = request(method, f"{self.base}{path}", purpose="crm.frappe_crm", headers=self.headers,
                               params=params, json=body, raise_for_status=False, timeout=30, retry=method == "GET")
        except OutboundError as error:
            raise FrappeCrmError(tr("Frappe CRM nicht erreichbar: {error}", error=error)) from error
        if response.status_code in (401, 403):
            raise FrappeCrmError(tr("Frappe CRM lehnt den Zugang ab – API-Schlüssel und Rechte des Benutzers prüfen."))
        if response.status_code == 404 and _exc_type(response) not in ("", "DoesNotExistError"):
            raise Rejected(_message(response))
        if response.status_code == 404:
            if missing_ok:
                return None
            raise FrappeCrmError(tr("In Frappe CRM nicht gefunden – ist Frappe CRM auf dieser Adresse installiert?"))
        if _exc_type(response) == "DuplicateEntryError":
            raise Duplicate(_message(response))
        if response.status_code in (400, 409, 417):  # etwa ein Name, den Frappe nicht nimmt (`NameError`)
            raise Rejected(_message(response))
        if response.status_code >= 400:
            raise FrappeCrmError(tr("Frappe CRM antwortet mit {status_code}: {value}", status_code=response.status_code, value=_message(response)))
        try:
            return response.json()
        except ValueError as error:
            raise FrappeCrmError(tr("Frappe CRM antwortet nicht mit JSON – stimmt die Adresse?")) from error

    @staticmethod
    def _path(doctype: str, name: str = "") -> str:
        return f"/api/resource/{quote(doctype)}" + (f"/{quote(name, safe='')}" if name else "")

    def list(self, doctype: str, *, fields=("name",), filters=None, order_by: str = "") -> list[dict]:
        found: list[dict] = []
        while True:
            params = {"fields": json.dumps(list(fields)), "limit_start": len(found), "limit_page_length": PAGE}
            if filters:
                params["filters"] = json.dumps(filters)
            if order_by:
                params["order_by"] = order_by
            page = (self._call("GET", self._path(doctype), params=params) or {}).get("data") or []
            found += [row for row in page if isinstance(row, dict)]
            if len(page) < PAGE:
                return found

    def insert(self, doctype: str, values: dict) -> dict:
        return (self._call("POST", self._path(doctype), body=values) or {}).get("data") or {}

    def update(self, doctype: str, name: str, values: dict) -> dict:
        return (self._call("PUT", self._path(doctype, name), body=values) or {}).get("data") or {}

    def delete(self, doctype: str, name: str) -> None:
        self._call("DELETE", self._path(doctype, name), missing_ok=True)

    def exists(self, doctype: str, name: str) -> bool:
        return bool(self.list(doctype, filters=[["name", "=", name]]))

    def user_named(self, email: str) -> str:
        """Das Konto drueben mit dieser E-Mail - sein Name (meist die E-Mail, beim Administrator nicht),
        leer, wenn es keins gibt. Je Client einmal gefragt."""
        cache = self.__dict__.setdefault("_users", {})
        if email not in cache:
            rows = self.list("User", filters=[["email", "=", email], ["enabled", "=", 1]])
            cache[email] = str(rows[0]["name"]) if rows else ""
        return cache[email]

    def logged_user(self) -> str:
        return str((self._call("GET", "/api/method/frappe.auth.get_logged_user") or {}).get("message") or "")

    def time_zone(self) -> str:
        data = (self._call("GET", "/api/method/frappe.client.get_time_zone") or {}).get("message") or {}
        return str(data.get("time_zone") or "") if isinstance(data, dict) else ""

    def url(self, kind: str, name: str = "") -> str:
        """Wo man den Satz in Frappe CRM oeffnet - ohne Namen die Liste."""
        path = {"organization": "organizations", "contact": "contacts", "deal": "deals", "activity": "notes"}[kind]
        return f"{self.public}/crm/{path}" + (f"/{quote(name, safe='')}" if name else "")


def _exc_type(response) -> str:
    try:
        return str(response.json().get("exc_type") or "")
    except ValueError:
        return ""


def _message(response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text[:200]
    text = data.get("exception") or data.get("message") or ""
    if not text and data.get("_server_messages"):
        try:
            text = json.loads(json.loads(data["_server_messages"])[0]).get("message", "")
        except (ValueError, KeyError, IndexError, TypeError):
            text = ""
    return str(text)[:200]


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `frappe` aus Sicht des CRM: Benutzer und Frappe CRM."""
    try:
        client = FrappeCrm.for_connection(connection)
        user = client.logged_user()
        statuses = client.list("CRM Deal Status")
    except FrappeCrmError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": f"angemeldet als {user} · Frappe CRM mit {len(statuses)} Deal-Status"}
