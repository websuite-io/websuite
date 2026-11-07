"""
Der Weg zur Erweiterung auf dem Server von Libre Workspace.

Eingestellt in der Oberflaeche (Einrichtung, App „Server", `connection.py`) oder
ueber die Umgebung - die Datei geht vor:

- ``MODULSTACK_LW_EXT_URL`` - Vorgabe ``http://127.0.0.1:11124``
- ``MODULSTACK_LW_EXT_KEY`` - der Schluessel aus ``libreworkspace-modulstack-key``

Alle Aufrufe laufen ueber den ausgehenden Client des Core und stehen damit im
Protokoll (Zweck ``libreworkspace``) - ohne den Schluessel.
"""

from core.backend.outbound import OutboundError, request as outbound

from .connection import setting
from core.backend.i18n import tr

DEFAULT_URL = "http://127.0.0.1:11124"


class ExtensionError(Exception):
    """Etwas, das die Oberflaeche zeigen soll - mit dem Status fuer den Browser."""

    def __init__(self, message: str, status: int = 503):
        super().__init__(message)
        self.status = status


def base_url() -> str:
    return (setting("url", "MODULSTACK_LW_EXT_URL") or DEFAULT_URL).rstrip("/")


def key() -> str:
    return setting("key", "MODULSTACK_LW_EXT_KEY")


def configured() -> bool:
    return bool(key())


def portal_url() -> str:
    """Das Portal von Libre Workspace fuer Links in der Verwaltung (``MODULSTACK_LW_PORTAL_URL``)."""
    return (setting("portal_url", "MODULSTACK_LW_PORTAL_URL") or "").rstrip("/")


def forward(method: str, path: str, *, query: str = "", body: bytes = b"", content_type: str = "",
            data: dict | None = None, files: list | None = None, timeout: float = 60):
    """
    Eine Anfrage unveraendert durchreichen - Methode, Pfad, Abfrage, Inhalt.

    Gibt die Antwort der Erweiterung zurueck, auch mit Fehlerstatus: ein 409
    "hardware_insufficient" oder ein 400 mit Feldfehlern gehoert so zur
    Oberflaeche, wie die Erweiterung ihn schickt. Formulare (Symbol einer Kachel)
    kommen als ``data``/``files`` und gehen neu als multipart hinaus.
    """
    if not configured():
        raise ExtensionError(tr("Die Verbindung zu Libre Workspace ist nicht eingerichtet."))
    headers = {"Authorization": f"Bearer {key()}", "Accept": "application/json"}
    if content_type:
        headers["Content-Type"] = content_type
    url = f"{base_url()}/api/v2/{path.lstrip('/')}" + (f"?{query}" if query else "")
    payload = {"data": data, "files": files} if files is not None or data is not None else {"content": body or None}
    if "data" in payload:
        headers.pop("Content-Type", None)  # httpx setzt ihn samt neuer Grenze
    try:
        response = outbound(
            method, url, headers=headers, purpose="libreworkspace",
            timeout=timeout, raise_for_status=False, **payload,
        )
    except OutboundError as exc:
        raise ExtensionError(tr("Libre Workspace antwortet nicht ({exc}).", exc=exc)) from exc
    if response.status_code in (401, 403) and "Schlüssel" in response.text:
        raise ExtensionError(tr("Libre Workspace lehnt den Schlüssel ab."), 502)
    return response


def stream(path: str, *, query: str = ""):
    """Eine grosse Antwort der Erweiterung durchreichen (Datei aus der Sicherung): ``(response, chunks)``."""
    from core.backend.outbound import stream as outbound_stream

    if not configured():
        raise ExtensionError(tr("Die Verbindung zu Libre Workspace ist nicht eingerichtet."))
    url = f"{base_url()}/api/v2/{path.lstrip('/')}" + (f"?{query}" if query else "")
    try:
        return outbound_stream("GET", url, headers={"Authorization": f"Bearer {key()}"}, purpose="libreworkspace",
                               timeout=httpx_timeout())
    except OutboundError as exc:
        raise ExtensionError(tr("Libre Workspace antwortet nicht ({exc}).", exc=exc)) from exc


def httpx_timeout():
    """Lesen darf beim Durchreichen lange dauern - eine Datei aus der Sicherung kann gross sein."""
    import httpx

    return httpx.Timeout(300.0, connect=5.0)


def get(path: str, **params) -> dict:
    """``GET /api/v2/<path>`` bei der Erweiterung, als JSON."""
    if not configured():
        raise ExtensionError(tr("Die Verbindung zu Libre Workspace ist nicht eingerichtet."))
    try:
        response = outbound(
            "GET", f"{base_url()}/api/v2/{path.lstrip('/')}",
            params=params or None,
            headers={"Authorization": f"Bearer {key()}", "Accept": "application/json"},
            purpose="libreworkspace",
            timeout=30,
        )
        return response.json()
    except OutboundError as exc:
        if exc.status in (401, 403):
            raise ExtensionError(tr("Libre Workspace lehnt den Schlüssel ab."), 502) from exc
        if exc.status == 404:
            # Eine aeltere Erweiterung kennt den Pfad nicht (etwa `health/` vor Server 0.1.3).
            raise ExtensionError(tr("Die Erweiterung auf dem Server kennt das noch nicht – bitte aktualisieren."),
                                 404) from exc
        raise ExtensionError(tr("Libre Workspace antwortet nicht ({exc}).", exc=exc)) from exc
    except ValueError as exc:
        raise ExtensionError(tr("Libre Workspace hat keine lesbare Antwort geschickt."), 502) from exc
