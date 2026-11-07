"""
Der Draht zu n8n - die oeffentliche REST-API unter `/api/v1/`.

Angemeldet wird mit `X-N8N-API-KEY` (n8n → Einstellungen → n8n API). Ein Workflow ist JSON:
`name`, `nodes`, `connections`, `settings`; `active`, `tags` und `id` setzt n8n selbst und lehnt
sie beim Anlegen ab. Webhooks eines eingeschalteten Workflows hoeren unter `/webhook/<pfad>` -
wenige Sekunden nach dem Einschalten. Geprueft gegen n8n 2.44.
"""

from __future__ import annotations

import time

from core.backend.outbound import OutboundError, request
from modules.automationen.public import ProviderError
from core.backend.i18n import tr

#: Pausen, bevor ein Loeschen nach dem Ausschalten wiederholt wird (n8n antwortet kurz mit 409).
DELETE_PAUSES = (0.5, 1.0, 2.0, 4.0)


class Busy(ProviderError):
    """n8n ist mit dem Workflow noch beschaeftigt (409) - gleich noch einmal."""


class Client:
    def __init__(self, url: str, api_key: str):
        self.base = url.strip().rstrip("/")
        if not api_key:
            raise ProviderError(tr("Der API-Schlüssel von n8n fehlt in der Verbindung."))
        self.headers = {"X-N8N-API-KEY": api_key, "Accept": "application/json"}

    @classmethod
    def for_connection(cls, connection) -> "Client":
        return cls(connection.url, connection.secret or "")

    def _call(self, method: str, path: str, *, body=None, params=None, missing_ok: bool = False):
        try:
            response = request(method, f"{self.base}/api/v1{path}", purpose="automationen.n8n", headers=self.headers,
                               json=body, params=params, raise_for_status=False, timeout=30, retry=method == "GET")
        except OutboundError as error:
            raise ProviderError(tr("n8n nicht erreichbar: {error}", error=error)) from error
        if response.status_code == 401:
            raise ProviderError(tr("n8n lehnt den API-Schlüssel ab."))
        if response.status_code == 404:
            if missing_ok:
                return None
            raise ProviderError(tr("In n8n nicht gefunden."))
        if response.status_code == 409:
            raise Busy(f"n8n ist noch beschäftigt: {_message(response)}")
        if response.status_code >= 400:
            raise ProviderError(tr("n8n antwortet mit {status_code}: {value}", status_code=response.status_code, value=_message(response)))
        try:
            return response.json()
        except ValueError:
            return None

    def workflows(self, limit: int = 1) -> list[dict]:
        return (self._call("GET", "/workflows", params={"limit": limit}) or {}).get("data") or []

    def create_workflow(self, workflow: dict) -> dict:
        return self._call("POST", "/workflows", body=workflow) or {}

    def workflow(self, workflow_id: str) -> dict:
        return self._call("GET", f"/workflows/{workflow_id}") or {}

    def update_workflow(self, workflow_id: str, workflow: dict) -> dict:
        """Nur `name`, `nodes`, `connections`, `settings` - den Rest lehnt n8n ab."""
        body = {key: workflow[key] for key in ("name", "nodes", "connections", "settings") if key in workflow}
        return self._call("PUT", f"/workflows/{workflow_id}", body=body) or {}

    def executions(self, workflow_id: str, limit: int = 10) -> list[dict]:
        params = {"workflowId": workflow_id, "limit": limit}
        return (self._call("GET", "/executions", params=params) or {}).get("data") or []

    def activate(self, workflow_id: str) -> None:
        self._call("POST", f"/workflows/{workflow_id}/activate")

    def deactivate(self, workflow_id: str) -> None:
        self._call("POST", f"/workflows/{workflow_id}/deactivate")

    def delete_workflow(self, workflow_id: str) -> None:
        """
        Ausschalten, dann loeschen - n8n 2.x loescht keinen eingeschalteten Workflow („Cannot
        delete a published workflow“). Ein schon geloeschter ist kein Fehler.
        """
        self._call("POST", f"/workflows/{workflow_id}/deactivate", missing_ok=True)
        for pause in (*DELETE_PAUSES, None):
            try:
                self._call("DELETE", f"/workflows/{workflow_id}", missing_ok=True)
                return
            except Busy:
                # „Workflow is still being unpublished“ - das Ausschalten laeuft noch.
                if pause is None:
                    raise
                time.sleep(pause)

    def create_credential(self, name: str, kind: str, data: dict) -> dict:
        return self._call("POST", "/credentials", body={"name": name, "type": kind, "data": data}) or {}


def _message(response) -> str:
    try:
        data = response.json()
    except ValueError:
        return (response.text or "")[:200]
    return str(data.get("message") or data)[:200] if isinstance(data, dict) else str(data)[:200]


#: Was der Schluessel der WebSuite in n8n darf (siehe docs/module/automationen, „Geprueft mit n8n“).
SCOPES = ["workflow:create", "workflow:read", "workflow:update", "workflow:delete", "workflow:list",
          "workflow:activate", "workflow:deactivate", "credential:create", "execution:read", "execution:list"]


def setup_owner(url: str, email: str, password: str) -> str:
    """
    Ein frisch installiertes n8n einrichten: den Besitzer anlegen, dann mit dessen Sitzung einen
    API-Schluessel fuer die WebSuite ausstellen. Gibt den Schluessel zurueck.

    Das ist die interne API von n8n (`/rest/…`, geprueft mit 2.44) - nicht die oeffentliche; bei
    einem Update von n8n neu pruefen. Das Cookie geht von Hand mit: n8n setzt es `Secure`.
    """
    base = url.strip().rstrip("/")

    def call(method: str, path: str, body: dict, cookie: str = ""):
        headers = {"Accept": "application/json", **({"Cookie": f"n8n-auth={cookie}"} if cookie else {})}
        try:
            return request(method, f"{base}/rest{path}", purpose="automationen.n8n", headers=headers, json=body,
                           raise_for_status=False, timeout=30, retry=False)
        except OutboundError as error:
            raise ProviderError(tr("n8n nicht erreichbar: {error}", error=error)) from error

    owner = call("POST", "/owner/setup", {"email": email, "firstName": "WebSuite", "lastName": "Automationen",
                                          "password": password})
    if owner.status_code in (400, 403) and "already" in owner.text.lower():
        raise ProviderError(tr("n8n hat schon einen Besitzer – dort einen API-Schlüssel erzeugen und verbinden."))
    if owner.status_code >= 400:
        raise ProviderError(tr("n8n legt den Besitzer nicht an: {value}", value=_message(owner)))
    cookie = next((h.split(";", 1)[0].split("=", 1)[1] for h in owner.headers.get_list("set-cookie")
                   if h.startswith("n8n-auth=")), "")
    if not cookie:
        raise ProviderError(tr("n8n hat keine Sitzung geliefert."))
    created = call("POST", "/api-keys", {"label": "WebSuite", "expiresAt": None, "scopes": SCOPES}, cookie)
    key = str(((created.json() if created.status_code < 400 else {}) or {}).get("data", {}).get("rawApiKey") or "")
    if not key:
        raise ProviderError(tr("n8n stellt keinen API-Schlüssel aus: {value}", value=_message(created)))
    return key


def test_connection(connection) -> dict:
    """Fuer Einstellungen → Verbindungen: erreichbar, Schluessel gueltig."""
    try:
        Client.for_connection(connection).workflows()
    except ProviderError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": "n8n antwortet, der API-Schlüssel gilt."}
