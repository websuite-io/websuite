"""
Der eine Draht zu Frappe - REST unter `/api/resource/<DocType>` und `/api/method/…`.

Hervorgegangen aus dem Client von Frappe CRM (`crm.frappe_crm`); was jede Frappe-App braucht,
steht hier einmal: Anmelden mit `Authorization: token <api_key>:<api_secret>`, Blaettern,
`quote` fuer Namen, Fehlerklassen, Zeitlimits ueber den Weg nach aussen des Core
(`core.backend.outbound`) und wo man einen Satz in Frappe oeffnet (`url`).

Geprueft gegen Frappe 16 mit Helpdesk, Frappe CRM und Insights (26.10.2026):

- `frappe.auth.get_logged_user` - wer der Schluessel ist.
- `frappe.utils.change_log.get_versions` - `{app: {title, version, branch, …}}` aller Apps der Site.
  Fehlt das (aeltere Versionen, gesperrt), steht dasselbe im Single *Installed Applications*
  (Tabelle `installed_applications`: `app_name`, `app_version`, `git_branch`).
- `frappe.apps.get_apps` - die Apps mit eigener Oberflaeche (`name`, `title`, `route`) wie auf `/apps`.
- `frappe.utils.print_format.download_pdf` - ein Satz als PDF (Rechnungen der Buchhaltung).
"""

from __future__ import annotations

import html
import json
import logging
import re
import time
from urllib.parse import quote

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request

logger = logging.getLogger(__name__)

#: So viele Zeilen je Seite - Frappe liefert ohne Angabe nur 20.
PAGE = 200
TIMEOUT = 30
#: So heissen Frappe-Apps (Python-Pakete) - alles andere ist kein App-Name.
APP_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class FrappeError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann."""


class NotConfigured(FrappeError):
    """Es ist keine Verbindung `frappe` gewaehlt."""


class Unreachable(FrappeError):
    """Frappe antwortet nicht (Netz, Zeitlimit) - an der Verbindung liegt es."""


class Denied(FrappeError):
    """Frappe lehnt den Schluessel ab (401/403)."""


class NotFound(FrappeError):
    """Den Satz oder die Methode gibt es drueben nicht (404)."""


class Rejected(FrappeError):
    """Frappe lehnt den Satz ab (Pruefung, 400/409/417) - am Satz liegt es, nicht an der Verbindung."""


class Duplicate(Rejected):
    """Den Namen gibt es drueben schon."""


def _slug(doctype: str) -> str:
    """Wie Frappe einen DocType in der Adresse schreibt: `Sales Invoice` → `sales-invoice`."""
    return doctype.strip().lower().replace(" ", "-")


class FrappeClient:
    def __init__(self, url: str, api_key: str, api_secret: str, public_url: str = "", *, purpose: str = "frappe",
                 timeout: float = TIMEOUT):
        self.base = (url or "").strip().rstrip("/")
        self.public = (public_url or url or "").strip().rstrip("/")
        if not self.base:
            raise FrappeError(tr("Die Verbindung hat keine Adresse."))
        if not api_key or not api_secret:
            raise FrappeError(tr("API-Schlüssel oder Geheimnis fehlt in der Verbindung."))
        self.headers = {"Authorization": f"token {api_key}:{api_secret}", "Accept": "application/json"}
        self.purpose = purpose
        self.timeout = timeout
        #: Eine Gesamtfrist (`time.monotonic()`) ueber alle Aufrufe dieses Clients - etwa fuer ein Widget,
        #: das mehrere Aufrufe braucht. Jeder Aufruf bekommt hoechstens die Zeit, die noch bleibt.
        self.deadline: float | None = None

    @classmethod
    def for_connection(cls, connection, *, purpose: str = "frappe") -> "FrappeClient":
        options = connection.options or {}
        return cls(connection.url, str(options.get("api_key") or ""), connection.secret or "",
                   str(options.get("public_url") or ""), purpose=purpose)

    # --- Der Aufruf ------------------------------------------------------------------

    def _call(self, method: str, path: str, *, params=None, body=None, missing_ok: bool = False, raw: bool = False):
        timeout, retry = self.timeout, method == "GET"
        if self.deadline is not None:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0.2:
                raise Unreachable(tr("Frappe nicht erreichbar: {error}", error=tr("Zeit abgelaufen")))
            # Ohne Wiederholung, wenn die Zeit knapp ist - sonst liefe die Frist zweimal ab.
            timeout, retry = min(timeout, remaining), retry and remaining > 2 * timeout
        try:
            response = request(method, f"{self.base}{path}", purpose=self.purpose, headers=self.headers,
                               params=params, json=body, raise_for_status=False, timeout=timeout,
                               retry=retry)
        except OutboundError as error:
            raise Unreachable(tr("Frappe nicht erreichbar: {error}", error=error)) from error
        if response.status_code in (401, 403):
            raise Denied(tr("Frappe lehnt den Zugang ab – API-Schlüssel und Rechte des Benutzers prüfen."))
        if response.status_code == 404 and _exc_type(response) not in ("", "DoesNotExistError"):
            raise Rejected(_message(response))
        if response.status_code == 404:
            if missing_ok:
                return None
            raise NotFound(tr("In Frappe nicht gefunden – ist die App auf dieser Adresse installiert?"))
        if _exc_type(response) == "DuplicateEntryError":
            raise Duplicate(_message(response))
        if response.status_code in (400, 409, 417):
            raise Rejected(_message(response))
        if response.status_code >= 400:
            raise FrappeError(tr("Frappe antwortet mit {status_code}: {value}", status_code=response.status_code,
                                 value=_message(response)))
        if raw:
            return response
        try:
            return response.json()
        except ValueError as error:
            raise FrappeError(tr("Frappe antwortet nicht mit JSON – stimmt die Adresse?")) from error

    @staticmethod
    def _path(doctype: str, name: str = "") -> str:
        """
        `/api/resource/<DocType>[/<Name>]` - beide ganz kodiert (`safe=''`): ein `/` im DocType oder
        Namen bleibt ein Teil davon und fuehrt nie auf einen anderen Pfad; `.` und `..` gibt es nicht.
        """
        if str(doctype).strip() in ("", ".", "..") or (name and str(name).strip() in (".", "..")):
            raise Rejected(tr("Diesen Satz gibt es in Frappe nicht."))
        return f"/api/resource/{quote(doctype, safe='')}" + (f"/{quote(name, safe='')}" if name else "")

    def method(self, name: str, *, params=None, missing_ok: bool = False):
        """Eine freigegebene Methode (`frappe.client.get_time_zone`) - ihr `message`."""
        data = self._call("GET", f"/api/method/{quote(name)}", params=params, missing_ok=missing_ok)
        return None if data is None else data.get("message")

    def post_method(self, name: str, body: dict | None = None, *, missing_ok: bool = False, raw: bool = False):
        """
        Eine freigegebene Methode mit JSON-Rumpf (POST) - fuer Argumente, die keine Zeichenkette sind
        (`filters` als Objekt, `args` von `run_doc_method`). Antwort wie `method()`; mit `raw=True` die
        rohe Antwort (eine Datei, etwa CSV).
        """
        data = self._call("POST", f"/api/method/{quote(name)}", body=body or {}, missing_ok=missing_ok, raw=raw)
        if raw or data is None:
            return data
        return data.get("message") if isinstance(data, dict) else data

    # --- Saetze ------------------------------------------------------------------------

    def list(self, doctype: str, *, fields=("name",), filters=None, order_by: str = "", limit: int = 0) -> list[dict]:
        """Alle Zeilen (oder hoechstens `limit`), seitenweise geholt."""
        found: list[dict] = []
        while True:
            size = min(PAGE, limit - len(found)) if limit else PAGE
            params = {"fields": json.dumps(list(fields)), "limit_start": len(found), "limit_page_length": size}
            if filters:
                params["filters"] = json.dumps(filters)
            if order_by:
                params["order_by"] = order_by
            page = (self._call("GET", self._path(doctype), params=params) or {}).get("data") or []
            found += [row for row in page if isinstance(row, dict)]
            if len(page) < size or (limit and len(found) >= limit):
                return found

    def get(self, doctype: str, name: str, *, missing_ok: bool = False) -> dict | None:
        data = self._call("GET", self._path(doctype, name), missing_ok=missing_ok)
        return None if data is None else (data.get("data") or {})

    def insert(self, doctype: str, values: dict) -> dict:
        return (self._call("POST", self._path(doctype), body=values) or {}).get("data") or {}

    def update(self, doctype: str, name: str, values: dict) -> dict:
        return (self._call("PUT", self._path(doctype, name), body=values) or {}).get("data") or {}

    def delete(self, doctype: str, name: str) -> None:
        self._call("DELETE", self._path(doctype, name), missing_ok=True)

    def exists(self, doctype: str, name: str) -> bool:
        return bool(self.list(doctype, filters=[["name", "=", name]], limit=1))

    def pdf(self, doctype: str, name: str) -> bytes:
        """Der Satz als PDF im Standard-Druckformat (`frappe.utils.print_format.download_pdf`) - roh."""
        response = self._call("GET", "/api/method/frappe.utils.print_format.download_pdf",
                              params={"doctype": doctype, "name": name}, raw=True)
        return response.content

    # --- Die Instanz -------------------------------------------------------------------

    def logged_user(self) -> str:
        return str(self.method("frappe.auth.get_logged_user") or "")

    def time_zone(self) -> str:
        data = self.method("frappe.client.get_time_zone") or {}
        return str(data.get("time_zone") or "") if isinstance(data, dict) else ""

    def installed_apps(self) -> list[dict]:
        """
        Die Apps auf der Site: `[{name, title, version, branch}]`, Frappe zuerst, sonst nach Namen.

        Zuerst `get_versions` (was der Dialog „Info“ von Frappe zeigt); ohne das der Single
        *Installed Applications*.
        """
        apps: list[dict] = []
        try:
            versions = self.method("frappe.utils.change_log.get_versions", missing_ok=True)
        except (Unreachable, Denied):
            raise
        except FrappeError:  # umbenannt oder kaputt - der Single sagt dasselbe
            versions = None
        if isinstance(versions, dict) and versions:
            for name, info in versions.items():
                info = info if isinstance(info, dict) else {}
                apps.append({"name": str(name), "title": str(info.get("title") or name),
                             "version": str(info.get("version") or ""), "branch": str(info.get("branch") or "")})
        else:
            single = self.get("Installed Applications", "Installed Applications", missing_ok=True) or {}
            for row in single.get("installed_applications") or []:
                if isinstance(row, dict) and row.get("app_name"):
                    apps.append({"name": str(row["app_name"]), "title": str(row.get("app_name")),
                                 "version": str(row.get("app_version") or ""), "branch": str(row.get("git_branch") or "")})
        apps = [app for app in apps if APP_NAME.match(app["name"])]
        return sorted(apps, key=lambda app: (app["name"] != "frappe", app["name"]))

    def app_routes(self) -> dict[str, str]:
        """`{app: route}` der Apps mit eigener Oberflaeche (`/helpdesk`, `/crm`) - leer, wenn Frappe das nicht kennt."""
        try:
            rows = self.method("frappe.apps.get_apps", missing_ok=True) or []
        except FrappeError:
            return {}
        found: dict[str, str] = {}
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            name, route = str(row.get("name") or ""), str(row.get("route") or "")
            # Nur Pfade dieser Instanz - nie eine fremde Adresse aus der Antwort.
            if APP_NAME.match(name) and route.startswith("/") and not route.startswith("//"):
                found[name] = route
        return found

    # --- Wohin im Browser ----------------------------------------------------------------

    def url(self, doctype: str = "", name: str = "") -> str:
        """Wo man einen Satz in Frappe oeffnet (`/app/<doctype>/<name>`); ohne Namen die Liste, ohne DocType den Desk."""
        if not doctype:
            return f"{self.public}/app"
        return f"{self.public}/app/{quote(_slug(doctype), safe='')}" + (f"/{quote(name, safe='')}" if name else "")

    def page(self, path: str) -> str:
        """Eine Seite der Instanz (`/helpdesk`) - nur Pfade, nie eine andere Adresse."""
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError(path)
        return f"{self.public}{path}"


def _exc_type(response) -> str:
    try:
        data = response.json()
    except ValueError:
        return ""
    return str(data.get("exc_type") or "") if isinstance(data, dict) else ""


_TAG = re.compile(r"<[^<>]+>")  # `[^<>]`: endet am naechsten `<` - linear, auch ohne `>`


def _message(response) -> str:
    """
    Die Meldung von Frappe fuer Menschen - aus `_server_messages` (die Saetze, die Frappe selbst dem
    Benutzer zeigt), sonst `message`, ohne HTML, kurz. `exception` und `exc` (Klasse, SQL, Pfade,
    Traceback) gehen nur ins Protokoll, nie nach aussen.
    """
    try:
        data = response.json()
    except ValueError:
        logger.info("Frappe antwortet %s ohne JSON: %s", response.status_code, response.text[:500])
        return tr("Frappe lehnt die Anfrage ab.")
    if not isinstance(data, dict):
        return tr("Frappe lehnt die Anfrage ab.")
    if data.get("exception") or data.get("exc"):
        logger.info("Frappe antwortet %s: %s", response.status_code,
                    str(data.get("exception") or data.get("exc"))[:1000])
    text = ""
    if data.get("_server_messages"):
        try:
            text = json.loads(json.loads(data["_server_messages"])[0]).get("message", "")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            text = ""
    if not text and isinstance(data.get("message"), str):
        text = data["message"]
    text = " ".join(html.unescape(_TAG.sub("", str(text or ""))).split())
    return text[:200] or tr("Frappe lehnt die Anfrage ab.")
