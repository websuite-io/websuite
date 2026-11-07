"""
Der Draht zu Vaultwarden - nur zum Pruefen der Verbindung.

`GET /api/config` beantwortet Vaultwarden ohne Anmeldung mit seiner Konfiguration (wie der
Bitwarden-Server); daran erkennt man, dass hinter der Adresse wirklich ein Tresor steht.
"""

from core.backend.outbound import OutboundError, request


def test_connection(connection) -> dict:
    """Fuer Einstellungen → Verbindungen: erreichbar, und es ist Vaultwarden (oder Bitwarden)."""
    base = (connection.url or "").strip().rstrip("/")
    try:
        response = request("GET", f"{base}/api/config", purpose="zugaenge.vaultwarden",
                           raise_for_status=False, timeout=15, retry=True)
    except OutboundError as error:
        return {"ok": False, "detail": f"Vaultwarden nicht erreichbar: {error}"}
    if response.status_code != 200:
        return {"ok": False, "detail": f"Vaultwarden antwortet mit {response.status_code}."}
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict) or "version" not in data:
        return {"ok": False, "detail": "Unter dieser Adresse antwortet kein Vaultwarden."}
    return {"ok": True, "detail": f"Vaultwarden antwortet (Version {data['version']})."}
