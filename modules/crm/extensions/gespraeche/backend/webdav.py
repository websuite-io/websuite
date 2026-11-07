"""
Dateien eines Gespraechs im Kundenordner in Nextcloud - WebDAV unter `remote.php/dav/files/<benutzer>`.

Den Kundenordner nennt das CRM (`crm/public.organization_folder`, gefuehrt von `crm.nextcloud`); die
Verbindung (Art `nextcloud`) und der Client kommen aus dem Core (`core.backend.outbound.webdav`, seit
Core 1.3.8):

- `make_folders`: `MKCOL` je Stufe des Unterordners: 201 angelegt, 405 gibt es schon.
- `put_new`: `PUT` mit `If-None-Match: *` und fester Laenge, gestreamt aus dem Zwischenspeicher:
  Nextcloud schreibt nur, wenn es die Datei noch nicht gibt (sonst 412, dann mit Zaehler
  `name (2).mp4`) - ueberschrieben wird nie. Ohne Wiederholung.
- `open`: `GET` durchgereicht mit `Range`, zum Abspielen.

Der Kundenordner ist schon gesaeubert (`crm.nextcloud`); der Unterordner wird hier gesaeubert
(`subfolder`), Namen mit `files.clean_name`.
"""

from __future__ import annotations

import re

from core.backend.i18n import tr
from core.backend.outbound import webdav as dav
from core.backend.outbound.webdav import MAX_TRIES, WebDavError, numbered  # noqa: F401 - wie bisher
from core.backend.platform import connections

from .files import UNSAFE

PURPOSE = "crm.gespraeche"
KIND = "nextcloud"
FOLDER = "Gespräche"
UPLOAD_TIMEOUT = dav.UPLOAD_TIMEOUT


class NextcloudError(WebDavError):
    """Eine Meldung, die man einem Menschen zeigen kann."""


def subfolder(day: str, label: str) -> str:
    """`Gespräche/2026-10-28 Closing` - ohne Zeichen, die Nextcloud oder Windows nicht moegen."""
    text = re.sub(r"\s+", " ", UNSAFE.sub("_", f"{day} {label}".strip())).strip().strip(".")[:100] or day
    return f"{FOLDER}/{text}"


class Files(dav.WebDav):
    def __init__(self, url: str, username: str, password: str):
        if not url or not username or not password:
            raise NextcloudError(tr("Adresse, Benutzer oder App-Passwort fehlt in der Verbindung."))
        base = url.strip().rstrip("/")
        super().__init__(dav.nextcloud_root(base, username), (username, password), purpose=PURPOSE,
                         service="Nextcloud", web=base, error=NextcloudError)
        self.base, self.username = base, username

    @classmethod
    def for_connection(cls, connection) -> "Files":
        return cls(connection.url, str((connection.options or {}).get("username") or ""), connection.secret or "")

    @classmethod
    def for_id(cls, connection_id: str) -> "Files":
        connection = connections.get(connection_id, KIND)
        if connection is None:
            raise NextcloudError(tr("Die Verbindung zu Nextcloud gibt es nicht mehr."))
        return cls.for_connection(connection)

    def put_new(self, folder: str, name: str, uploaded, size: int, content_type: str) -> dict:  # type: ignore[override]
        """Die Datei in `folder`, ohne etwas zu ueberschreiben - `{path, name, url}`."""
        placed = super().put_new(folder, name, uploaded, size=size, content_type=content_type)
        return {"path": placed["path"], "name": placed["name"], "url": self.link(folder, placed["file_id"])}
