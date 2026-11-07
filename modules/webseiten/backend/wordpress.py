"""
Der Draht zum Plugin „WebSuite für WordPress" (`modules/webseiten/wordpress/websuite/`).

WordPress gibt verfuegbare Updates nicht ueber seine normale REST-API heraus; das Plugin
meldet sie unter `GET /wp-json/websuite/v1/status` - nur fuer einen Administrator, angemeldet
mit einem Anwendungspasswort (WordPress → Profil → Anwendungspasswörter). Ohne „schoene"
Permalinks gibt es `/wp-json/` nicht; dann geht derselbe Weg ueber `?rest_route=`.

Die Anmeldung geht zweimal mit: als `Authorization` und als `X-WebSuite-Authorization`. Manche
Server (Apache mit PHP-FPM) reichen die erste nicht an PHP weiter; das Plugin nimmt dann die
zweite (ab 0.2.1).
"""

from __future__ import annotations

import base64
from urllib.parse import urljoin, urlsplit

from core.backend.outbound import OutboundError, request
from core.backend.platform import connections

from .models import normalize_url
from core.backend.i18n import tr

PATH = "/websuite/v1/status"
#: Der Namensraum des Plugins - WordPress nennt ihn im REST-Index jedem, auch ohne Anmeldung.
NAMESPACE = "websuite/v1"
MAX_REDIRECTS = 3


class WordPressError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann."""


def _base(url: str) -> str:
    return url.strip().rstrip("/")


def _code(response) -> str:
    """Der Fehlercode von WordPress (`rest_forbidden`, `incorrect_password` …) - oder leer."""
    try:
        data = response.json()
    except ValueError:
        return ""
    return str(data.get("code") or "") if isinstance(data, dict) else ""


def fetch_status(url: str, username: str, password: str) -> dict:
    """Der Bericht des Plugins - oder `WordPressError` mit dem Grund."""
    if not username or not password:
        raise WordPressError(tr("Benutzer oder Anwendungspasswort fehlt in der Verbindung."))
    base = _base(url)
    response = None
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    for address in (f"{base}/wp-json{PATH}", f"{base}/?rest_route={PATH}"):
        try:
            response = request("GET", address, purpose="webseiten.wordpress", auth=(username, password),
                               headers={"X-WebSuite-Authorization": f"Basic {token}"},
                               raise_for_status=False, timeout=20)
        except OutboundError as error:
            raise WordPressError(tr("Nicht erreichbar: {error}", error=error)) from error
        if response.status_code != 404:
            break
    if response.status_code == 404:
        raise WordPressError(tr("Das Plugin „WebSuite für WordPress“ fehlt oder ist nicht aktiviert."))
    if response.status_code == 403:
        raise WordPressError(tr("Angemeldet, aber das Konto ist kein Administrator."))
    if response.status_code == 401:
        if _code(response) == "rest_forbidden":
            # Niemand angemeldet. WordPress sagt hier auch bei falschem Passwort nicht mehr
            # (geprueft gegen WordPress 7.1) - warum, weiss erst `/ping`.
            raise WordPressError(_why_nobody(base, username, password))
        raise WordPressError(tr("Benutzer oder Anwendungspasswort falsch."))
    if response.status_code >= 400:
        raise WordPressError(tr("WordPress antwortet mit {status_code}.", status_code=response.status_code))
    try:
        data = response.json()
    except ValueError as error:
        raise WordPressError(tr("Die Antwort ist kein JSON – steht ein Sicherheits-Plugin davor?")) from error
    if not isinstance(data, dict) or "wp_version" not in data:
        raise WordPressError(tr("Unerwartete Antwort des Plugins."))
    return data


def _index(address: str):
    """Den REST-Index holen, Weiterleitungen folgen (http → https, ohne → mit www)."""
    for _ in range(MAX_REDIRECTS + 1):
        # Die Adresse tippt ein Benutzer ein - nur Ziele im Internet, bei jeder Weiterleitung neu.
        response = request("GET", address, purpose="webseiten.probe", raise_for_status=False,
                           retry=False, attempts=1, timeout=10, public_only=True)
        if response.status_code not in (301, 302, 303, 307, 308) or "location" not in response.headers:
            return response
        address = urljoin(address, response.headers["location"])
    return None


def probe(url: str) -> dict:
    """
    Ohne Anmeldung nachsehen: Ist das WordPress, und antwortet das Plugin schon? - fuer den
    Knopf „Plugin installieren“. Der REST-Index nennt seine Namensraeume jedem; nur die und
    die Adresse von WordPress werden abgefragt (`_fields`), nicht die ganze Liste der Routen.

    `admin` ist die Adresse von wp-admin - aus dem Index, weil WordPress auch in einem
    Unterordner liegen kann.
    """
    base = _base(normalize_url(url))
    if urlsplit(base).scheme not in ("http", "https") or not urlsplit(base).netloc:
        return {"wordpress": False, "plugin": False, "admin": ""}
    for address in (f"{base}/wp-json/?_fields=namespaces,url", f"{base}/?rest_route=/&_fields=namespaces,url"):
        try:
            response = _index(address)
        except OutboundError:
            break
        if response is None or response.status_code >= 400:
            continue
        try:
            data = response.json()
        except ValueError:
            continue
        namespaces = data.get("namespaces") if isinstance(data, dict) else None
        if not isinstance(namespaces, list):
            continue
        site = str(data.get("url") or base).rstrip("/")
        if urlsplit(site).scheme not in ("http", "https"):
            site = base
        return {"wordpress": True, "plugin": NAMESPACE in namespaces, "admin": f"{site}/wp-admin/"}
    return {"wordpress": False, "plugin": False, "admin": ""}


def _why_nobody(base: str, username: str, password: str) -> str:
    """
    WordPress sah niemanden angemeldet. Warum, sagt `/ping` des Plugins (ab 0.2.2), mit
    derselben Anmeldung gefragt: kam sie an, gehen Anwendungspasswoerter, gibt es schon eins.
    """
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    data = None
    for address in (f"{base}/wp-json/websuite/v1/ping", f"{base}/?rest_route=/websuite/v1/ping"):
        try:
            response = request("GET", address, purpose="webseiten.wordpress", auth=(username, password),
                               headers={"X-WebSuite-Authorization": f"Basic {token}"},
                               raise_for_status=False, retry=False, attempts=1, timeout=10)
        except OutboundError:
            break
        if response.status_code == 200:
            try:
                data = response.json()
            except ValueError:
                data = None
            break
    if not isinstance(data, dict):
        return ("WordPress nimmt die Anmeldung nicht an – meist stimmen Benutzer oder Anwendungspasswort "
                "nicht. Mit der neuesten Fassung des Plugins steht hier genauer, woran es liegt.")
    received = data.get("received") if isinstance(data.get("received"), dict) else {}
    passwords = data.get("app_passwords") if isinstance(data.get("app_passwords"), dict) else {}
    if not passwords.get("available"):
        return ("Anwendungspasswörter sind in WordPress abgeschaltet – meist von einem Sicherheits-Plugin, "
                "oder WordPress erkennt hinter dem Proxy kein HTTPS.")
    if not passwords.get("in_use"):
        return ("Auf dieser Seite gibt es noch kein Anwendungspasswort – in WordPress unter Benutzer → Profil "
                "→ Anwendungspasswörter eines anlegen.")
    if not received.get("authorization") and not received.get("websuite"):
        return "Die Anmeldung kommt bei WordPress nicht an – ein Proxy oder eine Firewall davor filtert sie."
    return ("Die Anmeldung kommt an, aber WordPress nimmt sie nicht an – Benutzer oder Anwendungspasswort "
            "falsch. Benutzer ist der Anmeldename (oder die E-Mail) des Kontos, zu dem das Passwort gehört.")


def normalize(data: dict) -> dict:
    """Nur, was gespeichert wird - in fester Form, egal was das Plugin sonst mitschickt."""

    def entries(items) -> list[dict]:
        out = []
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict):
                out.append({key: str(item.get(key) or "")[:200] for key in ("name", "version", "new_version")})
        return out

    raw = data.get("updates") if isinstance(data.get("updates"), dict) else {}
    updates = {kind: entries(raw.get(kind)) for kind in ("core", "plugins", "themes")}
    health = data.get("health") if isinstance(data.get("health"), dict) else {}
    return {
        "wp_version": str(data.get("wp_version") or "")[:20],
        "php_version": str(data.get("php_version") or "")[:20],
        "updates": updates,
        "updates_count": sum(len(v) for v in updates.values()),
        "health": {key: int(health[key]) for key in ("good", "recommended", "critical")
                   if isinstance(health.get(key), (int, float))},
    }


def credentials(connection) -> tuple[str, str]:
    return str((connection.options or {}).get("username") or ""), connection.secret or ""


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `wordpress` (Einstellungen → Verbindungen)."""
    try:
        data = fetch_status(connection.url, *credentials(connection))
    except WordPressError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": f"WordPress {data.get('wp_version')}"}


def connection_in_use(connection) -> list[str]:
    from .models import Website

    return ["webseiten.connection.usedBy"] if Website.objects.filter(connection_id=str(connection.id)).exists() else []


def connection_for(website):
    return connections.get(website.connection_id, "wordpress")
