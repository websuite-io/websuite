"""
Die Dateien einer Nextcloud ueber WebDAV - nur, was der Ordner am Kunden braucht.

Der Client selbst steht im Core (`core.backend.outbound.webdav`, seit Core 1.3.8): `kind` (PROPFIND,
Tiefe 0: Ordner, Datei oder fehlt) und `make_folders` (MKCOL je Stufe). Hier bleibt nur, was die
Erweiterung dazu sagt: die Anmeldung aus der Verbindung (Art `nextcloud`, Benutzer und App-Passwort)
und ihre Fehlerart.
"""

from __future__ import annotations

from core.backend.i18n import tr
from core.backend.outbound import webdav as dav
from core.backend.outbound.webdav import FILE, FOLDER, MISSING, WebDavError  # noqa: F401 - wie bisher

PURPOSE = "crm.nextcloud"


class NextcloudError(WebDavError):
    """Eine Meldung, die man einem Menschen zeigen kann."""


class WebDav(dav.WebDav):
    def __init__(self, url: str, username: str, password: str):
        if not url or not username or not password:
            raise NextcloudError(tr("Adresse, Benutzer oder App-Passwort fehlt in der Verbindung."))
        base = url.strip().rstrip("/")
        super().__init__(dav.nextcloud_root(base, username), (username, password),
                         purpose=PURPOSE, service="Nextcloud", web=base, error=NextcloudError)
        self.base, self.username = base, username

    @classmethod
    def for_connection(cls, connection) -> "WebDav":
        return cls(connection.url, str((connection.options or {}).get("username") or ""), connection.secret or "")


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `nextcloud`: kommt man an die eigenen Dateien?"""
    try:
        found = WebDav.for_connection(connection).kind("/")
    except NextcloudError as error:
        return {"ok": False, "detail": str(error)}
    if found != FOLDER:
        return {"ok": False, "detail": tr("Die Dateien des Benutzers sind nicht erreichbar.")}
    return {"ok": True, "detail": tr("Dateien erreichbar")}
