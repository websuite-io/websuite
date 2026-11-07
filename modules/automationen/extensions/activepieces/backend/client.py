"""
Der Draht zu Activepieces - die REST-API unter `/api/v1/`.

Angemeldet wird mit E-Mail und Passwort (`/authentication/sign-in`): API-Schluessel gibt es nur in
der Enterprise Edition. Die Anmeldung liefert ein Token und das Projekt des Kontos; darin legt
die WebSuite ihre Flows an. Ein Flow wird angelegt (`POST /flows`), dann mit einer Operation
befuellt (`IMPORT_FLOW`) und veroeffentlicht (`LOCK_AND_PUBLISH` - das schaltet ihn auch ein).
Ein Webhook-Ausloeser hoert unter `/api/v1/webhooks/<flow>`. Geprueft gegen Activepieces 0.82.
"""

from __future__ import annotations

from core.backend.outbound import OutboundError, request
from modules.automationen.public import ProviderError
from core.backend.i18n import tr


class Client:
    def __init__(self, url: str, email: str, password: str):
        self.base = url.strip().rstrip("/")
        if not email or not password:
            raise ProviderError(tr("E-Mail oder Passwort für Activepieces fehlen in der Verbindung."))
        self.email, self.password = email, password
        self.token, self.project_id = "", ""

    @classmethod
    def for_connection(cls, connection) -> "Client":
        return cls(connection.url, str((connection.options or {}).get("username") or ""), connection.secret or "")

    def _send(self, method: str, path: str, *, body=None, params=None, headers=None):
        try:
            return request(method, f"{self.base}/api/v1{path}", purpose="automationen.activepieces",
                           headers={"Accept": "application/json", **(headers or {})}, json=body, params=params,
                           raise_for_status=False, timeout=30, retry=method == "GET")
        except OutboundError as error:
            raise ProviderError(tr("Activepieces nicht erreichbar: {error}", error=error)) from error

    def sign_in(self) -> None:
        response = self._send("POST", "/authentication/sign-in", body={"email": self.email, "password": self.password})
        if response.status_code in (400, 401, 403):
            raise ProviderError(tr("Activepieces lehnt E-Mail oder Passwort ab."))
        if response.status_code >= 400:
            raise ProviderError(tr("Activepieces antwortet mit {status_code}: {value}", status_code=response.status_code, value=_message(response)))
        data = _json(response) or {}
        self.token, self.project_id = str(data.get("token") or ""), str(data.get("projectId") or "")
        if not self.token or not self.project_id:
            raise ProviderError(tr("Activepieces hat keine Anmeldung mit Projekt geliefert."))

    def project(self) -> str:
        """Das Projekt des Kontos - nach der Anmeldung bekannt."""
        if not self.token:
            self.sign_in()
        return self.project_id

    def _call(self, method: str, path: str, *, body=None, params=None, missing_ok: bool = False):
        self.project()
        response = self._send(method, path, body=body, params=params, headers={"Authorization": f"Bearer {self.token}"})
        if response.status_code == 401:
            raise ProviderError(tr("Activepieces lehnt die Anmeldung ab."))
        if response.status_code == 404:
            if missing_ok:
                return None
            raise ProviderError(tr("In Activepieces nicht gefunden."))
        if response.status_code == 409 and missing_ok:
            # „Flow … is already being DELETING“ - jemand loescht ihn schon.
            return None
        if response.status_code >= 400:
            raise ProviderError(tr("Activepieces antwortet mit {status_code}: {value}", status_code=response.status_code, value=_message(response)))
        return _json(response)

    def flows(self, limit: int = 1) -> list[dict]:
        params = {"projectId": self.project(), "limit": limit}
        return (self._call("GET", "/flows", params=params) or {}).get("data") or []

    def create_flow(self, name: str) -> dict:
        return self._call("POST", "/flows", body={"displayName": name, "projectId": self.project()}) or {}

    def flow(self, flow_id: str) -> dict:
        return self._call("GET", f"/flows/{flow_id}") or {}

    def operate(self, flow_id: str, kind: str, request_body: dict) -> dict:
        """Eine Operation am Flow (`IMPORT_FLOW`, `LOCK_AND_PUBLISH`, `CHANGE_STATUS` …) - gibt den Flow zurueck."""
        return self._call("POST", f"/flows/{flow_id}", body={"type": kind, "request": request_body}) or {}

    def import_flow(self, flow_id: str, name: str, trigger: dict) -> dict:
        return self.operate(flow_id, "IMPORT_FLOW", {"displayName": name, "trigger": trigger, "schemaVersion": SCHEMA})

    def publish(self, flow_id: str) -> dict:
        """Den neuesten Stand veroeffentlichen - schaltet den Flow auch ein."""
        return self.operate(flow_id, "LOCK_AND_PUBLISH", {})

    def set_status(self, flow_id: str, enabled: bool) -> dict:
        return self.operate(flow_id, "CHANGE_STATUS", {"status": "ENABLED" if enabled else "DISABLED"})

    def rename(self, flow_id: str, name: str) -> dict:
        return self.operate(flow_id, "CHANGE_NAME", {"displayName": name})

    def delete_flow(self, flow_id: str) -> None:
        """Ein schon geloeschter (oder gerade geloeschter) Flow ist kein Fehler."""
        self._call("DELETE", f"/flows/{flow_id}", missing_ok=True)

    def runs(self, flow_id: str, limit: int = 10) -> list[dict]:
        params = {"projectId": self.project(), "flowId": flow_id, "limit": limit}
        return (self._call("GET", "/flow-runs", params=params) or {}).get("data") or []

    def connection_names(self) -> set[str]:
        """Die Kennungen (`externalId`) der Verbindungen im Projekt - so nennen Flows sie."""
        params = {"projectId": self.project(), "limit": 1000}
        return {str(c.get("externalId")) for c in (self._call("GET", "/app-connections", params=params) or {}).get("data") or []}

    def put_secret(self, external_id: str, name: str, secret: str) -> None:
        """Eine Verbindung „Geheimer Text“ anlegen oder ersetzen - verschluesselt in Activepieces."""
        self._call("POST", "/app-connections", body={
            "externalId": external_id, "displayName": name, "pieceName": "@activepieces/piece-http",
            "projectId": self.project(), "type": "SECRET_TEXT",
            "value": {"type": "SECRET_TEXT", "secret_text": secret},
        })


#: Die Fassung des Flow-Formats, in der die Vorlagen geschrieben sind (Activepieces 0.82: 20).
SCHEMA = "20"


def _json(response):
    try:
        return response.json()
    except ValueError:
        return None


def _message(response) -> str:
    data = _json(response)
    if data is None:
        return (response.text or "")[:200]
    if isinstance(data, dict):
        params = data.get("params") if isinstance(data.get("params"), dict) else {}
        return str(data.get("message") or params.get("message") or data.get("code") or data)[:200]
    return str(data)[:200]


def sign_up(url: str, email: str, password: str) -> None:
    """
    Das erste Konto eines frisch installierten Activepieces anlegen - es wird Administrator. Gibt es
    schon eins, lehnt Activepieces weitere Anmeldungen ohne Einladung ab.
    """
    api = Client(url, email, password)
    response = api._send("POST", "/authentication/sign-up", body={
        "email": email, "password": password, "firstName": "WebSuite", "lastName": "Automationen",
        "trackEvents": False, "newsLetter": False,
    })
    if response.status_code in (401, 403, 409):
        raise ProviderError(tr("Activepieces hat schon ein Konto – mit dessen E-Mail und Passwort verbinden."))
    if response.status_code >= 400:
        raise ProviderError(tr("Activepieces legt das Konto nicht an: {value}", value=_message(response)))


def test_connection(connection) -> dict:
    """Fuer Einstellungen → Verbindungen: erreichbar, Anmeldung gilt."""
    try:
        Client.for_connection(connection).flows()
    except ProviderError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": "Activepieces antwortet, die Anmeldung gilt."}
