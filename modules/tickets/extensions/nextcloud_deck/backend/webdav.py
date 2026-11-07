"""
Dateien in Nextcloud ablegen (Deck 0.2) - WebDAV unter `remote.php/dav/files/<benutzer>/<pfad>`.

Der Client steht im Core (`core.backend.outbound.webdav`, seit Core 1.3.8):

- `make_folders`: `MKCOL` je Stufe des Ordners: 201 angelegt, 405 gibt es schon.
- `put_new`: `PUT` mit `If-None-Match: *`: Nextcloud schreibt nur, wenn es die Datei noch nicht gibt,
  sonst 412. Dann mit Zaehler: `O1T4 bild (2).png`, `(3)` … - ueberschrieben wird nie. Ohne
  Wiederholung: kaeme die Antwort auf einen gelungenen PUT nicht an, legte ein zweiter Versuch eine Kopie an.
- Die Antwort traegt `OC-FileId` (`00000123oc…`): daraus der Link `index.php/f/123` (`link`).

Namen werden gesaeubert (`file_name`, `clean_folder` - die Regeln des Core); den Ordner des Kunden
prueft schon das CRM (`crm.nextcloud`).
"""

from __future__ import annotations

from core.backend.i18n import tr
from core.backend.outbound import webdav as dav
from core.backend.outbound.webdav import MAX_FOLDER, MAX_NAME, MAX_TRIES, UNSAFE_NAME as UNSAFE, clean_folder, numbered  # noqa: F401

from .deck import DeckError

PURPOSE = "tickets.nextcloud_deck"


def file_name(number: str, original: str) -> str:
    """`<Ticketnummer> <Originalname>`, gesaeubert und hoechstens `MAX_NAME` Zeichen (die Endung bleibt)."""
    return dav.clean_name(original, prefix=number)


class Files(dav.WebDav):
    def __init__(self, url: str, username: str, password: str):
        if not url or not username or not password:
            raise DeckError(tr("Benutzer oder App-Passwort fehlt in der Verbindung."))
        base = url.strip().rstrip("/")
        super().__init__(dav.nextcloud_root(base, username), (username, password), purpose=PURPOSE,
                         service="Nextcloud", web=base, error=DeckError)
        self.base, self.username = base, username

    @classmethod
    def for_connection(cls, connection) -> "Files":
        return cls(connection.url, str((connection.options or {}).get("username") or ""), connection.secret or "")

    def put_new(self, folder: str, name: str, content: bytes, content_type: str) -> dict:  # type: ignore[override]
        """Die Datei in `folder`, ohne etwas zu ueberschreiben - `{path, name, file_id}`."""
        return super().put_new(folder, name, content, content_type=content_type, timeout=120)
