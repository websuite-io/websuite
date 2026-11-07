"""
Der Draht zu Frappe Helpdesk - REST von Frappe unter `/api/resource/<DocType>` und `/api/method/…`.

Geprueft gegen Helpdesk 1.31 auf Frappe 15 (20.10.2026):

- *HD Ticket*: `subject`, `description` (HTML), `raised_by` (E-Mail), `customer`, `status`
  (Link auf *HD Ticket Status*, dessen `category` `Open`, `Paused` oder `Resolved` ist), `modified`.
  Beim Anlegen legt Helpdesk die Beschreibung zusaetzlich als erste *Communication* ab.
- *Communication* mit `reference_doctype="HD Ticket"`: was Kunde (`Received`) und Team (`Sent`)
  einander schreiben - das sieht der Kunde. Interne Notizen sind *Comment* und bleiben drueben.
  Eine neue `Received` oeffnet das Ticket wieder (`on_communication_update`).
- *HD Customer* (`customer_name` ist zugleich der Name) und *Contact* mit Link auf den Kunden.

Angemeldet wird mit `Authorization: token <api_key>:<api_secret>` eines Agenten.
"""

from __future__ import annotations

import html
import json
import re

from core.backend.outbound import OutboundError, request, stream
from core.backend.i18n import tr

PAGE = 200


class HelpdeskError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann."""


class Helpdesk:
    def __init__(self, url: str, api_key: str, api_secret: str, public_url: str = ""):
        self.base = url.strip().rstrip("/")
        # Nur eine Web-Adresse wird ein Link im Browser (Ticket 1.0) - sonst die Adresse der API.
        public = (public_url or "").strip()
        self.public = (public if re.match(r"^https?://[^/\s]", public, re.I) else url).strip().rstrip("/")
        if not api_key or not api_secret:
            raise HelpdeskError(tr("API-Schlüssel oder Geheimnis fehlt in der Verbindung."))
        self.headers = {"Authorization": f"token {api_key}:{api_secret}", "Accept": "application/json"}

    @classmethod
    def for_connection(cls, connection) -> "Helpdesk":
        options = connection.options or {}
        return cls(connection.url, str(options.get("api_key") or ""), connection.secret or "",
                   str(options.get("public_url") or ""))

    def _call(self, method: str, path: str, *, params=None, body=None):
        try:
            response = request(method, f"{self.base}{path}", purpose="tickets.helpdesk", headers=self.headers,
                               params=params, json=body, raise_for_status=False, timeout=30, retry=method == "GET")
        except OutboundError as error:
            raise HelpdeskError(tr("Helpdesk nicht erreichbar: {error}", error=error)) from error
        if response.status_code in (401, 403):
            raise HelpdeskError(tr("Der Helpdesk lehnt den Zugang ab – API-Schlüssel und Rechte des Benutzers prüfen."))
        if response.status_code == 404:
            raise HelpdeskError(tr("Im Helpdesk nicht gefunden – ist Helpdesk auf dieser Adresse installiert?"))
        if response.status_code >= 400:
            raise HelpdeskError(tr("Der Helpdesk antwortet mit {status_code}: {value}", status_code=response.status_code, value=_message(response)))
        try:
            return response.json()
        except ValueError as error:
            raise HelpdeskError(tr("Der Helpdesk antwortet nicht mit JSON – stimmt die Adresse?")) from error

    # --- Allgemein -------------------------------------------------------------------

    def list(self, doctype: str, *, fields=("name",), filters=None, order_by: str = "") -> list[dict]:
        """Alle Zeilen, seitenweise geholt."""
        found: list[dict] = []
        while True:
            params = {"fields": json.dumps(list(fields)), "limit_start": len(found), "limit_page_length": PAGE}
            if filters:
                params["filters"] = json.dumps(filters)
            if order_by:
                params["order_by"] = order_by
            page = (self._call("GET", f"/api/resource/{doctype}", params=params) or {}).get("data") or []
            found += [row for row in page if isinstance(row, dict)]
            if len(page) < PAGE:
                return found

    def insert(self, doctype: str, values: dict) -> dict:
        return (self._call("POST", f"/api/resource/{doctype}", body=values) or {}).get("data") or {}

    def update(self, doctype: str, name: str, values: dict) -> dict:
        return (self._call("PUT", f"/api/resource/{doctype}/{name}", body=values) or {}).get("data") or {}

    def time_zone(self) -> str:
        """Die Zeitzone der Site - Frappe schreibt `creation` und `modified` ohne Zone in ihr."""
        data = (self._call("GET", "/api/method/frappe.client.get_time_zone") or {}).get("message") or {}
        return str(data.get("time_zone") or "") if isinstance(data, dict) else ""

    def logged_user(self) -> str:
        return str((self._call("GET", "/api/method/frappe.auth.get_logged_user") or {}).get("message") or "")

    # --- Helpdesk ----------------------------------------------------------------------

    def statuses(self) -> dict[str, str]:
        """`{Status: Kategorie}` - etwa `{"Open": "Open", "Replied": "Paused", "Resolved": "Resolved"}`."""
        return {row["name"]: str(row.get("category") or "") for row in
                self.list("HD Ticket Status", fields=("name", "category"))}

    def customers(self) -> list[str]:
        return [row["name"] for row in self.list("HD Customer", fields=("name",), order_by="name asc")]

    def ensure_customer(self, name: str) -> str:
        name = name.strip()[:140] or "Kunde"
        if self.list("HD Customer", filters=[["name", "=", name]]):
            return name
        return str(self.insert("HD Customer", {"customer_name": name}).get("name") or name)

    def ensure_contact(self, email: str, full_name: str, customer: str) -> None:
        """Den Kontakt zur E-Mail anlegen, wenn es ihn nicht gibt - verknuepft mit dem Kunden."""
        if not email or self.list("Contact", filters=[["email_id", "=", email]]):
            return
        first, _, last = (full_name or email.split("@")[0]).strip().partition(" ")
        self.insert("Contact", {
            "first_name": first[:140] or email, "last_name": last[:140],
            "email_ids": [{"email_id": email, "is_primary": 1}],
            "links": [{"link_doctype": "HD Customer", "link_name": customer}],
        })

    def tickets_since(self, modified: str) -> list[dict]:
        filters = [["modified", ">=", modified]] if modified else None
        return self.list("HD Ticket", fields=("name", "subject", "description", "status", "customer", "raised_by",
                                              "modified"), filters=filters, order_by="modified asc")

    def communications(self, ticket: str) -> list[dict]:
        return self.list("Communication", fields=("name", "sent_or_received", "sender", "sender_full_name", "content",
                                                  "creation", "communication_type"),
                         filters=[["reference_doctype", "=", "HD Ticket"], ["reference_name", "=", ticket]],
                         order_by="creation asc")

    def create_ticket(self, *, subject: str, description: str, customer: str, raised_by: str,
                      raised_by_name: str = "") -> dict:
        """
        Ein Ticket - mit `raised_by` wie ein Ticket aus einer E-Mail: ohne Beschreibung angelegt, dann
        die erste Nachricht vom Kunden; der Helpdesk uebernimmt sie als Beschreibung. So steht der
        Kunde als Absender da und nicht der Benutzer des API-Schluessels.
        """
        values = {"subject": subject[:140], "customer": customer,
                  # Kein Eingangs-Mail an den Kunden - er hat das Ticket selbst im Portal angelegt.
                  "via_customer_portal": 1}
        if not raised_by:
            return self.insert("HD Ticket", {**values, "description": to_html(description)})
        ticket = self.insert("HD Ticket", {**values, "raised_by": raised_by})
        self.add_communication(str(ticket["name"]), subject, body=description, received=True, sender=raised_by,
                               sender_name=raised_by_name)
        return ticket

    def add_communication(self, ticket: str, subject: str, *, body: str, received: bool, sender: str = "",
                          sender_name: str = "") -> str:
        """Eine Nachricht am Ticket - `received`: vom Kunden (oeffnet es wieder), sonst vom Team."""
        values = {
            "communication_type": "Communication", "communication_medium": "Email", "status": "Linked",
            "sent_or_received": "Received" if received else "Sent", "subject": f"Re: {subject}"[:140],
            "content": to_html(body), "reference_doctype": "HD Ticket", "reference_name": ticket,
        }
        if sender:
            values["sender"] = sender
        if sender_name:
            values["sender_full_name"] = sender_name[:140]
        return str(self.insert("Communication", values).get("name") or "")

    def upload_file(self, doctype: str, docname: str, name: str, content: bytes) -> dict:
        """Eine Datei an ein Dokument (privat) - `upload_file` von Frappe, als Formular."""
        try:
            response = request("POST", f"{self.base}/api/method/upload_file", purpose="tickets.helpdesk",
                               headers=self.headers, files={"file": (name, content)},
                               data={"doctype": doctype, "docname": docname, "is_private": "1"},
                               raise_for_status=False, timeout=60, retry=False)
        except OutboundError as error:
            raise HelpdeskError(tr("Helpdesk nicht erreichbar: {error}", error=error)) from error
        if response.status_code >= 400:
            raise HelpdeskError(tr("Der Helpdesk nimmt die Datei nicht an ({status_code}): {value}", status_code=response.status_code, value=_message(response)))
        return (response.json() or {}).get("message") or {}

    def files_of(self, doctype: str, names: list[str]) -> list[dict]:
        """Die Dateien an diesen Dokumenten (etwa den Nachrichten eines Tickets)."""
        if not names:
            return []
        return self.list("File", fields=("name", "file_url", "file_name", "file_size", "attached_to_name"),
                         filters=[["attached_to_doctype", "=", doctype], ["attached_to_name", "in", names]])

    def download(self, file_url: str, *, limit: int | None = None) -> bytes:
        """
        Eine Datei vom Helpdesk - mit `limit` nie mehr als das plus ein Byte gelesen (Ticket 1.0): eine
        groessere ist dann die Grenze plus ein Byte, und wer sie annimmt, lehnt sie ab.
        """
        # Nur ein Pfad auf dem Helpdesk - `@evil.example/x` oder eine volle Adresse schickte den
        # Schluessel an einen fremden Rechner (Sicherheits-Review 21.10.2026).
        if not str(file_url).startswith("/") or str(file_url).startswith("//"):
            raise HelpdeskError(tr("Die Datei liegt nicht auf dem Helpdesk."))
        if limit is None:
            try:
                response = request("GET", f"{self.base}{file_url}", purpose="tickets.helpdesk", headers=self.headers,
                                   raise_for_status=False, timeout=60, retry=True)
            except OutboundError as error:
                raise HelpdeskError(tr("Helpdesk nicht erreichbar: {error}", error=error)) from error
            if response.status_code >= 400:
                raise HelpdeskError(tr("Datei im Helpdesk nicht lesbar ({status_code}).", status_code=response.status_code))
            return response.content
        try:
            response, chunks = stream("GET", f"{self.base}{file_url}", purpose="tickets.helpdesk", headers=self.headers,
                                      timeout=60)
        except OutboundError as error:
            raise HelpdeskError(tr("Helpdesk nicht erreichbar: {error}", error=error)) from error
        data = bytearray()
        try:
            if response.status_code >= 400:
                raise HelpdeskError(tr("Datei im Helpdesk nicht lesbar ({status_code}).", status_code=response.status_code))
            for chunk in chunks:
                data.extend(chunk)
                if len(data) > limit:
                    break
        finally:
            chunks.close()
        return bytes(data[:limit + 1])

    def set_status(self, ticket: str, status: str) -> None:
        self.update("HD Ticket", ticket, {"status": status})

    def ticket_url(self, ticket: str = "") -> str:
        """Wo das Team das Ticket oeffnet - ohne Ticket die Liste."""
        return f"{self.public}/helpdesk/tickets/{ticket}" if ticket else f"{self.public}/helpdesk/tickets"


# --- Text ------------------------------------------------------------------------------

_BREAK = re.compile(r"<\s*(br|/p|/div|/li|/h[1-6]|/tr)\s*/?>", re.I)
_TAG = re.compile(r"<[^<>]+>")  # `[^<>]`: endet am naechsten `<` - linear, auch ohne `>`


def to_text(content: str) -> str:
    """HTML aus dem Helpdesk als schlichter Text fuer den Verlauf."""
    text = _BREAK.sub("\n", content or "")
    text = html.unescape(_TAG.sub("", text)).replace("\xa0", " ")
    lines = [line.rstrip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def to_html(text: str) -> str:
    """Schlichter Text aus der WebSuite als HTML: Absaetze und Zeilenumbrueche bleiben."""
    paragraphs = [p for p in re.split(r"\n\s*\n", (text or "").strip()) if p.strip()]
    return "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in paragraphs)


def _message(response) -> str:
    """Die Meldung von Frappe fuer Menschen - der Baustein des Moduls Frappe (`exception` nur ins Protokoll)."""
    from modules.frappe.public import frappe_message

    return frappe_message(response)


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `frappe` (Einstellungen → Verbindungen): Benutzer und Helpdesk."""
    try:
        client = Helpdesk.for_connection(connection)
        user = client.logged_user()
        statuses = client.statuses()
    except HelpdeskError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": f"angemeldet als {user} · Helpdesk mit {len(statuses)} Status"}
