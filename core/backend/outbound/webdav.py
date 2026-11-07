"""
WebDAV ueber den Weg nach aussen (Core 1.3.8, „Große Dateien“) - ein Client fuer alle Module.

Bis 1.3.8 stand ein kleiner WebDAV-Client in drei Erweiterungen (`crm.nextcloud`, `crm.gespraeche`,
`tickets.nextcloud_deck`). Jetzt gibt es ihn einmal, ueber `request`/`stream` aus `client.py` - mit
allem, was dort gilt: Zeitlimits, Protokoll, keine Weiterleitungen (auch nicht auf andere Hosts),
Demo-Sperre. Dazu, was nur WebDAV braucht:

- `PROPFIND` mit Tiefe 0 (`kind`, `stat`) und 1 (`list`). Die Antwort wird hoechstens `MAX_XML` Bytes
  gelesen und sicher geparst: nur UTF-8 (ohne Nullbytes), kein `<!DOCTYPE`/`<!ENTITY` (also keine
  Entitaeten, kein „Billion Laughs“, keine externen Dateien), dann `xml.etree` - keine Regex ueber das XML.
- `GET` gestreamt (`open`), mit `Range`, Groessengrenze und Gesamtfrist.
- `PUT` gestreamt (`put_new`) mit `If-None-Match: *`: geschrieben wird nur, wenn es die Datei noch
  nicht gibt (sonst 412, dann mit Zaehler `name (2).pdf`) - ueberschrieben wird nie. Ohne
  Wiederholung: kaeme die Antwort auf einen gelungenen PUT nicht an, legte ein zweiter eine Kopie an.
- `MKCOL` je Stufe (`make_folders`): 201 angelegt, 405 gibt es schon.
- `DELETE` und `MOVE` (ohne Ueberschreiben).

**Pfade.** Jeder Pfad ist absolut in der Ablage (`/Kunden/Acme/Freigegeben/a.pdf`) und wird vor dem
Aufruf geprueft (`checked`): kein `.`/`..` als Stufe, kein `\\`, keine Steuerzeichen. Zusammengesetzt
wird mit `join` - jede Stufe gesaeubert, ein Name mit `/` bleibt eine Stufe. Was Benutzer eingeben,
saeubern `clean_path` (ein Ordner, absolut), `clean_folder` (ein Unterordner, relativ) und `clean_name`
(ein Dateiname).

**Fehler.** `WebDavError` mit einer Meldung, die man einem Menschen zeigen kann, `status` und dem Anfang
der Antwort (`body`, nur fuer Pruefprogramme). Ein Modul gibt mit `error=` seine eigene Unterklasse
(oder eine Klasse mit derselben Unterschrift) an - so bleiben seine `except` wie sie waren.

    from core.backend.outbound.webdav import WebDav

    dav = WebDav.nextcloud(connection.url, user, secret, purpose="crm.nextcloud", service="Nextcloud")
    for entry in dav.list("/Kunden/Acme/Freigegeben"):
        ...
"""

from __future__ import annotations

import base64
import os
import re
import time
from dataclasses import dataclass, replace
from email.utils import parsedate_to_datetime
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

import httpx

from core.backend.i18n import tr

from . import client as _client
from .client import OutboundError

FOLDER, FILE, MISSING = "folder", "file", "missing"
#: So oft wird mit Zaehler versucht, bevor `put_new` aufgibt.
MAX_TRIES = 50
#: Groesste PROPFIND-Antwort, die gelesen wird - ein Ordner mit einigen tausend Dateien passt hinein.
MAX_XML = 4 * 1024 * 1024
#: Hoechstens so viele Eintraege liefert `list`.
MAX_ENTRIES = 5000
MAX_NAME = 200
MAX_FOLDER = 100
MAX_PATH = 400
MAX_PART = 200
#: Steuerzeichen (auch Zeilenumbruch, Tab, DEL und die aus Unicode C1) und der Backslash.
FORBIDDEN = re.compile(r"[\x00-\x1f\x7f-\x9f\\]")
#: Dazu, was Nextcloud oder Windows in Namen nicht moegen.
UNSAFE_NAME = re.compile(r'[\x00-\x1f\x7f-\x9f\\/:*?"<>|]')
#: DOCTYPE oder ENTITY, auch mit Leerraum nach `<!` - ohne Rueckschritte, linear.
DECLARATION = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)", re.IGNORECASE)

DAV = "{DAV:}"
OC = "{http://owncloud.org/ns}"
PROPFIND_BODY = (
    '<?xml version="1.0"?><d:propfind xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns"><d:prop>'
    "<d:resourcetype/><d:getcontentlength/><d:getlastmodified/><d:getcontenttype/><d:getetag/>"
    "<oc:fileid/></d:prop></d:propfind>"
)
PROPFIND_TIMEOUT = 20
UPLOAD_TIMEOUT = httpx.Timeout(30.0, read=600.0, write=600.0)
DOWNLOAD_TIMEOUT = httpx.Timeout(30.0, read=120.0)
#: Laenger darf ein Up- oder Download insgesamt nicht dauern (2 GB bei gut 1 MB/s).
TOTAL_SECONDS = 60 * 60


class WebDavError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann - `status` und `body` (Anfang) der Antwort."""

    def __init__(self, message: str, *, status: int | None = None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = (body or "")[:500]


class PathError(ValueError):
    """Ein Pfad oder Name, den der Client nicht nimmt - die Meldung ist fuer den, der ihn eingibt."""


# --- Pfade und Namen -------------------------------------------------------------------------------


def clean_path(value: str) -> str:
    """
    Ein Ordner in der Ablage, absolut und gesaeubert (`/Kunden/Bäckerei`) - leer, wenn nichts eingegeben
    ist. Doppelte `/` und `/` am Ende fallen weg; abgelehnt werden `.`/`..` als Stufe, Steuerzeichen,
    `\\`, die Wurzel selbst und mehr als `MAX_PATH` Zeichen.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if FORBIDDEN.search(text):
        raise PathError(tr("Der Pfad enthält ein Zeichen, das nicht geht (Steuerzeichen oder \\)."))
    parts = [part.strip() for part in text.split("/")]
    parts = [part for part in parts if part]
    if any(part in (".", "..") for part in parts):
        raise PathError(tr("„.“ und „..“ gehen nicht im Pfad."))
    if not parts:
        raise PathError(tr("Bitte einen Ordner angeben, nicht die oberste Ebene."))
    if any(len(part) > MAX_PART for part in parts):
        raise PathError(tr("Ein Ordnername ist zu lang (höchstens {max} Zeichen).", max=MAX_PART))
    path = "/" + "/".join(parts)
    if len(path) > MAX_PATH:
        raise PathError(tr("Der Pfad ist zu lang (höchstens {max} Zeichen).", max=MAX_PATH))
    return path


def clean_folder(value: str, limit: int = MAX_FOLDER) -> str:
    """
    Ein Unterordner aus Einstellungen (`Inbox`, auch `Eingang/Portal`), ohne `/` vorn und hinten - leer:
    der Ordner selbst. Mit `limit=0` ohne Laengengrenze (etwa um einen Ordner aus dem CRM noch einmal
    zu pruefen).
    """
    text = str(value or "").strip()
    if FORBIDDEN.search(text):
        raise PathError(tr("Der Unterordner enthält ein Zeichen, das nicht geht (Steuerzeichen oder \\)."))
    parts = [part.strip() for part in text.split("/") if part.strip()]
    if any(part in (".", "..") for part in parts):
        raise PathError(tr("„.“ und „..“ gehen nicht im Unterordner."))
    folder = "/".join(parts)
    if limit and len(folder) > limit:
        raise PathError(tr("Der Unterordner ist zu lang (höchstens {max} Zeichen).", max=limit))
    return folder


def clean_name(original: str, prefix: str = "", limit: int = MAX_NAME) -> str:
    """
    Ein Dateiname ohne Pfad, Steuer- und Sonderzeichen, ohne `.` vorn, hoechstens `limit` Zeichen (die
    Endung bleibt) - `prefix` davor (`O1T4 foto.png`). Nie leer: `datei`.
    """
    base = os.path.basename(str(original or "").replace("\\", "/")) or "datei"
    text = UNSAFE_NAME.sub("_", f"{prefix} {base}" if prefix else base)
    text = re.sub(r"\s+", " ", text).strip().lstrip(".").strip() or "datei"
    if len(text) > limit:
        stem, ext = os.path.splitext(text)
        ext = ext[:20]
        text = stem[: limit - len(ext)].rstrip() + ext
    return text


def numbered(name: str, n: int) -> str:
    """`bild.png`, 2 → `bild (2).png`."""
    stem, ext = os.path.splitext(name)
    return f"{stem} ({n}){ext}"


def checked(path: str) -> str:
    """Der Pfad, wenn er sicher ist (absolut, ohne `.`/`..`, `\\` und Steuerzeichen) - sonst `PathError`."""
    text = str(path or "")
    if not text.startswith("/") or FORBIDDEN.search(text):
        raise PathError(tr("Dieser Pfad geht nicht."))
    if any(part in (".", "..") for part in text.split("/")):
        raise PathError(tr("Dieser Pfad geht nicht."))
    return text


def join(base: str, *parts: str) -> str:
    """
    `base` und die Stufen darunter - jede Stufe gesaeubert (`clean_folder`), leere fallen weg. Das
    Ergebnis liegt immer unter `base`: `..` geht nicht, und `/` in einer Stufe trennt nur Stufen.
    """
    out = checked("/" + clean_folder(base, limit=0)) if base.strip("/") else ""
    for part in parts:
        sub = clean_folder(part, limit=0)
        if sub:
            out += "/" + sub
    return out or "/"


def inside(path: str, base: str) -> bool:
    """Liegt `path` unter `base` (nicht `base` selbst)? Beide gesaeubert."""
    return path.startswith(base.rstrip("/") + "/")


# --- Antworten -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Entry:
    """Ein Eintrag aus `PROPFIND` - `path` absolut in der Ablage, `name` die letzte Stufe."""

    path: str
    name: str
    folder: bool
    size: int = 0
    modified: str = ""
    content_type: str = ""
    etag: str = ""
    file_id: int | None = None


def parse_xml(body: bytes) -> ElementTree.Element:
    """Eine Antwort als XML - ohne DOCTYPE und Entitaeten, hoechstens `MAX_XML` Bytes."""
    if len(body) > MAX_XML:
        raise ValueError("zu gross")
    if b"\x00" in body or body.startswith((b"\xff\xfe", b"\xfe\xff")):
        # UTF-16/32: zwischen den Zeichen stuenden Nullbytes - die Pruefung darunter saehe kein `<!DOCTYPE`.
        raise ValueError("nur UTF-8")
    if DECLARATION.search(body):
        raise ValueError("DOCTYPE oder ENTITY")
    try:
        return ElementTree.fromstring(body)
    except ElementTree.ParseError as error:
        raise ValueError("kein XML") from error


def _text(prop: ElementTree.Element, tag: str) -> str:
    found = prop.find(tag)
    return (found.text or "").strip() if found is not None else ""


def _modified(value: str) -> str:
    try:
        return parsedate_to_datetime(value).isoformat() if value else ""
    except (TypeError, ValueError):
        return ""


def parse_multistatus(body: bytes, root_path: str) -> list[Entry]:
    """
    Die Eintraege einer `207 Multi-Status`. `root_path` ist der Pfad der Ablage in der Adresse
    (`/remote.php/dav/files/anna`); ein `href`, der nicht darunter liegt, wird `path=""`.
    Nur Eigenschaften mit Status 200 gelten.
    """
    tree = parse_xml(body)
    root = root_path.rstrip("/")
    out = []
    for response in tree.iter(f"{DAV}response"):
        href = _text(response, f"{DAV}href")
        raw = unquote(urlsplit(href).path)
        path = ""
        if raw == root or raw.startswith(root + "/"):
            path = "/" + raw[len(root):].strip("/")
            try:
                path = checked(path)
            except PathError:
                path = ""
        props = {}
        for propstat in response.iter(f"{DAV}propstat"):
            status = _text(propstat, f"{DAV}status")
            if status and " 200 " not in f"{status} ":
                continue
            prop = propstat.find(f"{DAV}prop")
            if prop is not None:
                props.setdefault("prop", []).append(prop)
        found = props.get("prop", [])

        def first(tag):
            for prop in found:
                value = _text(prop, tag)
                if value:
                    return value
            return ""

        folder = any(prop.find(f"{DAV}resourcetype/{DAV}collection") is not None for prop in found)
        size = first(f"{DAV}getcontentlength")
        file_id = first(f"{OC}fileid")
        out.append(Entry(
            path=path, name=path.rstrip("/").rsplit("/", 1)[-1] if path else "", folder=folder,
            size=int(size) if size.isdigit() else 0, modified=_modified(first(f"{DAV}getlastmodified")),
            content_type=first(f"{DAV}getcontenttype")[:100], etag=first(f"{DAV}getetag")[:100],
            file_id=int(file_id) if file_id.isdigit() else None,
        ))
        if len(out) > MAX_ENTRIES:
            break
    return out


class Limited:
    """
    Der Inhalt eines Downloads, Stueck fuer Stueck - bricht ab, wenn mehr kommt als `max_bytes` oder es
    laenger dauert als `seconds`. `close()` gibt die Verbindung frei (wie `client.Body`).
    """

    def __init__(self, chunks, *, max_bytes: int | None, seconds: float = TOTAL_SECONDS):
        self._chunks, self._max, self._deadline, self._seen = chunks, max_bytes, time.monotonic() + seconds, 0

    def __iter__(self):
        return self

    def __next__(self) -> bytes:
        chunk = next(self._chunks)
        self._seen += len(chunk)
        if (self._max is not None and self._seen > self._max) or time.monotonic() > self._deadline:
            self.close()
            raise OutboundError(tr("Der Download ist zu groß oder dauert zu lange."))
        return chunk

    def close(self) -> None:
        self._chunks.close()


def _timed(chunks, seconds: float):
    """Die Stuecke eines Uploads - bricht nach der Gesamtfrist ab."""
    deadline = time.monotonic() + seconds
    for chunk in chunks:
        if time.monotonic() > deadline:
            raise OutboundError(tr("Der Upload dauert zu lange."))
        yield chunk


def nextcloud_root(url: str, username: str) -> str:
    """Die Wurzel der Dateien eines Benutzers in Nextcloud - `https://cloud/remote.php/dav/files/anna`."""
    return f"{url.strip().rstrip('/')}/remote.php/dav/files/{quote(username, safe='')}"


# --- Der Client ------------------------------------------------------------------------------------


class WebDav:
    """
    Eine Ablage ueber WebDAV. `root` ist die Adresse der Wurzel (`https://cloud/remote.php/dav/files/anna`),
    `web` - wenn es eine gibt - die Adresse fuer Links im Browser (Nextcloud: die Adresse der Verbindung).
    """

    def __init__(self, root: str, auth: tuple[str, str], *, purpose: str, service: str = "WebDAV", web: str = "",
                 error: type[Exception] = WebDavError):
        self.root = root.strip().rstrip("/")
        self.root_path = urlsplit(self.root).path.rstrip("/")
        self.auth = auth
        self.purpose, self.service, self.web, self.error = purpose, service, web.strip().rstrip("/"), error

    @classmethod
    def nextcloud(cls, url: str, username: str, password: str, **kwargs) -> "WebDav":
        """Die Dateien eines Benutzers in Nextcloud: `remote.php/dav/files/<benutzer>`."""
        base = url.strip().rstrip("/")
        return cls(nextcloud_root(base, username), (username, password), web=base,
                   **{"service": "Nextcloud", **kwargs})

    def url(self, path: str) -> str:
        return self.root + quote(checked(path), safe="/")

    def _fail(self, message: str, response: httpx.Response | None = None):
        status = response.status_code if response is not None else None
        body = ""
        if response is not None:
            try:
                body = response.text
            except (httpx.ResponseNotRead, httpx.StreamError, UnicodeDecodeError):
                body = ""
        return self.error(message, status=status, body=body)

    def _headers(self, extra: dict | None = None) -> dict:
        token = base64.b64encode(f"{self.auth[0]}:{self.auth[1]}".encode()).decode()
        return {"Authorization": f"Basic {token}", **(extra or {})}

    def _denied(self, response: httpx.Response) -> None:
        if response.status_code in (401, 403):
            raise self._fail(tr("{service} lehnt den Zugang ab – Benutzer oder App-Passwort prüfen.",
                                service=self.service), response)

    def call(self, method: str, path: str, *, retry: bool = False, timeout=PROPFIND_TIMEOUT, headers=None,
             **kwargs) -> httpx.Response:
        """Ein Aufruf mit geladener Antwort - fuer kleine Antworten (`MKCOL`, `PUT`, `DELETE`, `MOVE`)."""
        try:
            response = _client.request(method, self.url(path), purpose=self.purpose, raise_for_status=False,
                                       retry=retry, timeout=timeout, headers=self._headers(headers), **kwargs)
        except PathError as error:
            raise self._fail(str(error)) from error
        except OutboundError as error:
            raise self._fail(tr("{service} nicht erreichbar: {error}", service=self.service, error=error)) from error
        self._denied(response)
        return response

    # Frueher hiess es so in den Erweiterungen (das Pruefprogramm von Deck nimmt es noch).
    _call = call

    def propfind(self, path: str, depth: str = "0") -> tuple[int, list[Entry]]:
        """`(status, eintraege)` - die Antwort hoechstens `MAX_XML` Bytes, nur bei 207 geparst."""
        headers = self._headers({"Depth": depth, "Content-Type": "application/xml; charset=utf-8"})
        tries = 3
        for attempt in range(1, tries + 1):
            try:
                response, chunks = _client.stream("PROPFIND", self.url(path), purpose=self.purpose, headers=headers,
                                                  content=PROPFIND_BODY, timeout=PROPFIND_TIMEOUT)
            except PathError as error:
                raise self._fail(str(error)) from error
            except OutboundError as error:
                if attempt < tries:
                    time.sleep(_client.BACKOFF[min(attempt - 1, len(_client.BACKOFF) - 1)])
                    continue
                raise self._fail(tr("{service} nicht erreichbar: {error}", service=self.service, error=error)) from error
            try:
                if response.status_code in _client.TRANSIENT_STATUS and attempt < tries:
                    time.sleep(_client.BACKOFF[min(attempt - 1, len(_client.BACKOFF) - 1)])
                    continue
                if response.status_code != 207:
                    self._denied(response)
                    return response.status_code, []
                body = bytearray()
                for chunk in chunks:
                    body += chunk
                    if len(body) > MAX_XML:
                        raise self._fail(tr("{service} antwortet mit zu viel auf einmal.", service=self.service))
                try:
                    return 207, parse_multistatus(bytes(body), self.root_path)
                except ValueError as error:
                    raise self._fail(tr("{service} antwortet nicht mit lesbarem WebDAV.", service=self.service)) from error
            finally:
                chunks.close()
        raise self._fail(tr("{service} nicht erreichbar: {error}", service=self.service, error="503"))

    def stat(self, path: str) -> Entry | None:
        """Der Eintrag selbst (Tiefe 0) - `None`, wenn es ihn nicht gibt."""
        status, entries = self.propfind(path, "0")
        if status == 404:
            return None
        if status != 207 or not entries:
            raise self._fail(tr("{service} antwortet mit {status_code}.", service=self.service, status_code=status))
        found = entries[0]
        return replace(found, path=checked(path), name=path.rstrip("/").rsplit("/", 1)[-1])

    def kind(self, path: str) -> str:
        """`folder`, `file` oder `missing`."""
        found = self.stat(path)
        if found is None:
            return MISSING
        return FOLDER if found.folder else FILE

    def list(self, path: str) -> list[Entry] | None:
        """
        Was direkt im Ordner liegt (Tiefe 1), ohne ihn selbst - `None`, wenn es ihn nicht gibt. Nur
        Eintraege genau eine Stufe darunter; was die Gegenseite sonst nennt, faellt weg.
        """
        folder = checked(path).rstrip("/") or "/"
        status, entries = self.propfind(folder, "1")
        if status == 404:
            return None
        if status != 207:
            raise self._fail(tr("{service} antwortet mit {status_code}.", service=self.service, status_code=status))
        prefix = folder.rstrip("/") + "/"
        return [entry for entry in entries
                if entry.path.startswith(prefix) and entry.name and "/" not in entry.path[len(prefix):]]

    def make_folders(self, path: str) -> None:
        """Den Ordner anlegen, mit allen Stufen davor, die fehlen."""
        current = ""
        for part in [p for p in checked(path).split("/") if p]:
            current += "/" + part
            response = self.call("MKCOL", current, timeout=20)
            if response.status_code not in (201, 405):
                raise self._fail(tr("{service} legt {path} nicht an ({status_code}).", service=self.service,
                                    path=current, status_code=response.status_code), response)

    def put_new(self, folder: str, name: str, content, *, size: int | None = None, content_type: str = "",
                timeout=UPLOAD_TIMEOUT, seconds: float = TOTAL_SECONDS) -> dict:
        """
        Die Datei in `folder`, ohne etwas zu ueberschreiben - `{path, name, file_id}`. `content`: Bytes oder
        eine hochgeladene Datei (`chunks()`, `seek()`), dann gestreamt mit `size` als Laenge.
        """
        if "/" in name or name in ("", ".", ".."):
            raise self._fail(tr("Dieser Pfad geht nicht."))
        headers = {"If-None-Match": "*", "Content-Type": (content_type or "application/octet-stream").split(";")[0]}
        if size is not None:
            headers["Content-Length"] = str(size)
        for n in range(1, MAX_TRIES + 1):
            candidate = name if n == 1 else numbered(name, n)
            path = f"{folder.rstrip('/')}/{candidate}"
            body = content
            if hasattr(content, "chunks"):
                content.seek(0)
                body = _timed(content.chunks(), seconds)
            response = self.call("PUT", path, content=body, timeout=timeout, headers=headers)
            if response.status_code == 412:
                continue
            if response.status_code not in (200, 201, 204):
                raise self._fail(tr("{service} nimmt die Datei nicht ({status_code}).", service=self.service,
                                    status_code=response.status_code), response)
            match = re.match(r"\d+", response.headers.get("OC-FileId", ""))
            return {"path": path, "name": candidate, "file_id": int(match.group()) if match else None}
        raise self._fail(tr("Zu viele Dateien mit dem Namen {name}.", name=name))

    def open(self, path: str, range_header: str = "", *, max_bytes: int | None = None, timeout=DOWNLOAD_TIMEOUT,
             seconds: float = TOTAL_SECONDS):
        """
        `(antwort, stuecke)` zum Durchreichen; `range_header` geht mit, wenn der Browser spult. Mehr als
        `max_bytes` (angekuendigt oder gekommen) bricht ab, ebenso nach `seconds`.
        """
        headers = self._headers({"Range": range_header} if range_header else None)
        try:
            response, chunks = _client.stream("GET", self.url(path), purpose=self.purpose, headers=headers,
                                              timeout=timeout)
        except PathError as error:
            raise self._fail(str(error)) from error
        except OutboundError as error:
            raise self._fail(tr("{service} nicht erreichbar: {error}", service=self.service, error=error)) from error
        if response.status_code not in (200, 206):
            chunks.close()
            self._denied(response)
            if response.status_code == 404:
                raise self._fail(tr("Die Datei liegt nicht mehr in {service}.", service=self.service), response)
            raise self._fail(tr("{service} antwortet mit {status_code}.", service=self.service,
                                status_code=response.status_code), response)
        length = response.headers.get("Content-Length", "")
        if max_bytes is not None and length.isdigit() and int(length) > max_bytes:
            chunks.close()
            raise self._fail(tr("Die Datei ist zu groß (höchstens {mb} MB).", mb=max_bytes // (1024 * 1024)))
        return response, Limited(chunks, max_bytes=max_bytes, seconds=seconds)

    def delete(self, path: str) -> bool:
        """Weg damit - `False`, wenn es schon weg war."""
        response = self.call("DELETE", path)
        if response.status_code == 404:
            return False
        if response.status_code not in (200, 204):
            raise self._fail(tr("{service} antwortet mit {status_code}.", service=self.service,
                                status_code=response.status_code), response)
        return True

    def move(self, source: str, target: str) -> None:
        """Verschieben oder umbenennen - nie ueber eine vorhandene Datei (`Overwrite: F`, sonst 412)."""
        response = self.call("MOVE", source, headers={"Destination": self.url(target), "Overwrite": "F"})
        if response.status_code not in (201, 204):
            raise self._fail(tr("{service} antwortet mit {status_code}.", service=self.service,
                                status_code=response.status_code), response)

    def link(self, folder: str, file_id: int | None = None) -> str:
        """Wo es im Browser aufgeht (Nextcloud) - ueber die Id der Datei (`/f/123`), sonst der Ordner."""
        if not self.web:
            return ""
        if file_id:
            return f"{self.web}/index.php/f/{file_id}"
        return f"{self.web}/index.php/apps/files/?dir={quote(folder, safe='/')}"
