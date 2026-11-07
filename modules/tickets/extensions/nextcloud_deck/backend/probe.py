"""
Das Pruefprogramm gegen eine echte Nextcloud: `manage.py nextcloud_probe` (Portal → Deck → Inbox).

Es geht den Weg, den die Erweiterung im Betrieb geht, mit ihren eigenen Bausteinen (`Deck`, `Files`,
`file_name`, `clean_folder`, der Rueckfall aus `sync.send_attachment`) - aber ohne Datenbank: keine
Warteschlange, keine Tickets, keine Karten-Zuordnung. Nur das Protokoll des Wegs nach aussen
(`OutboundCall`, ohne Inhalt und Kopf) schreibt der Core wie bei jedem Aufruf.

Schritte (jeder mit ✓/!/✗, Dauer, bei Fehler HTTP-Status und Anfang der Antwort):

1. Verbindung - Anmeldung (OCS `cloud/user`), Versionen von Nextcloud und Deck (`capabilities`).
2. Deck - Boards, das gewaehlte Board, Spalten, Labels, die Felder, die der Code liest.
3. Karte - anlegen, sich zuweisen, Kommentar schreiben und lesen, in die zweite Spalte schieben.
4. WebDAV - Ordner, Unterordner (`MKCOL`), Datei mit `If-None-Match: *`, zweiter Upload mit Zaehler,
   `OC-FileId` und der Link `index.php/f/<id>`.
5. Anhang an die Karte (Deck API v1.1, `type=file`) und der Rueckfall-Kommentar mit Link.
6. Kalender - `PROPFIND` der Kalender, `REPORT` fuer den Monat mit `<c:expand>`; nur die Anzahl.
7. Der Kartenlink `/index.php/apps/deck/board/{b}/card/{c}`.
8. Aufraeumen (ausser `--behalten`): nur, was das Programm selbst angelegt hat - Ordner nur leer.

Das Passwort steht nie in der Ausgabe (`scrub`), Koepfe werden nie ausgegeben.
"""

from __future__ import annotations

import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import quote, urlsplit

from django.utils import timezone

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request

from .deck import Deck, DeckError
from .models import DeckSettings
from .sync import ATTACHMENT_PREFIX
from .webdav import PURPOSE, Files, clean_folder, file_name, numbered

OK, WARN, FAIL, SKIP = "ok", "warn", "fail", "skip"
MARK = {OK: "✓", WARN: "!", FAIL: "✗", SKIP: "–"}

PROPFIND_BODY = ('<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/></d:prop>'
                 "</d:propfind>")
CAL_PROPFIND = ('<?xml version="1.0" encoding="utf-8"?><d:propfind xmlns:d="DAV:" '
                'xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop><d:displayname/><d:resourcetype/>'
                "<c:supported-calendar-component-set/></d:prop></d:propfind>")
CAL_QUERY = """<?xml version="1.0" encoding="utf-8"?>
<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
  <d:prop><c:calendar-data><c:expand start="{start}" end="{end}"/></c:calendar-data></d:prop>
  <c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
    <c:time-range start="{start}" end="{end}"/>
  </c:comp-filter></c:comp-filter></c:filter>
</c:calendar-query>"""
COLLECTION = re.compile(rb"<(?:[\w-]+:)?collection\s*/>")
RESPONSE = re.compile(rb"<(?:[\w-]+:)?response[\s>]")
CALENDAR = re.compile(rb"<(?:[\w-]+:)?calendar\s*/>")
HREF = re.compile(rb"<(?:[\w-]+:)?href>([^<]+)</(?:[\w-]+:)?href>")
#: Was der Code an einer Karte liest (`sync.py`, `dashboard.nextcloud`).
CARD_FIELDS = ("id", "title", "description", "labels", "duedate", "done", "archived", "assignedUsers")
COMMENT_FIELDS = ("id", "message", "actorDisplayName", "creationDateTime")
#: `type=file` an Karten gibt es seit Deck 1.3.
ATTACH_FROM = (1, 3)


class Stop(Exception):
    """Ein Schritt, ohne den die folgenden keinen Sinn haben."""


@dataclass
class Step:
    key: str
    title: str
    state: str = OK
    detail: str = ""
    ms: int = 0
    http: str = ""
    critical: bool = True


@dataclass
class Result:
    steps: list[Step] = field(default_factory=list)
    fixes: list[str] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return not any(s.state == FAIL and s.critical for s in self.steps)


def _raise(error: Exception):
    raise error


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", str(text or ""))[:3])


class Probe:
    def __init__(self, connection, board: str, *, folder: str = "", keep: bool = False, out=None):
        self.connection = connection
        self.secret = connection.secret or ""
        self.user = str((connection.options or {}).get("username") or "")
        self.base = (connection.url or "").strip().rstrip("/")
        self.auth = (self.user, self.secret)
        self.board_arg = str(board or "").strip()
        self.folder_arg = folder
        self.keep = keep
        self.out = out or (lambda line: None)
        self.result = Result()
        self.token = secrets.token_hex(3)
        self.stamp = timezone.localtime().strftime("%Y-%m-%d %H:%M:%S")
        # Was das Programm anlegt - nur das raeumt es weg.
        self.card: dict | None = None  # {"board", "stack", "id"}
        self.own_files: list[str] = []
        self.own_folders: list[str] = []
        self.uid = ""
        self.deck_version = ""
        self.board_id: int | None = None
        self.stacks: list[dict] = []
        self.target = ""
        self.upload: dict | None = None
        self.link = ""

    # --- Ausgabe ---------------------------------------------------------------------

    def scrub(self, text: str) -> str:
        text = str(text or "")
        if self.secret:
            text = text.replace(self.secret, "***")
        # Benutzer und Passwort in einer Adresse (https://name:passwort@host) - auch ein anderes als `secret`.
        text = re.sub(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s@]*@", r"\1***@", text)
        return re.sub(r"(?i)(authorization|cookie)\s*[:=]\s*\S+", r"\1: ***", text)

    def short(self, body: str) -> str:
        return self.scrub(re.sub(r"\s+", " ", str(body or "")).strip())[:200]

    def fix(self, text: str) -> None:
        if text not in self.result.fixes:
            self.result.fixes.append(text)

    def step(self, key: str, title: str, fn, *, critical: bool = True, stop: bool = False) -> Step:
        """`fn()` gibt den Text zurueck, oder `(Zustand, Text)`. Ein `DeckError` ist ✗."""
        step = Step(key, title, critical=critical)
        started = time.monotonic()
        try:
            value = fn()
            step.state, step.detail = value if isinstance(value, tuple) else (OK, value or "")
        except DeckError as error:
            step.state, step.detail = FAIL, str(error)
            if error.status is not None:
                step.http = f"HTTP {error.status}" + (f": {self.short(error.body)}" if error.body else "")
        except Stop as error:
            step.state, step.detail = FAIL, str(error)
        step.ms = int((time.monotonic() - started) * 1000)
        step.detail = self.scrub(step.detail)
        self.result.steps.append(step)
        self.out(self.line(step))
        if stop and step.state == FAIL:
            raise Stop(step.detail)
        return step

    def skip(self, key: str, title: str, why: str) -> None:
        step = Step(key, title, SKIP, why, critical=False)
        self.result.steps.append(step)
        self.out(self.line(step))

    def line(self, step: Step) -> str:
        text = f"{MARK[step.state]} {step.key} {step.title}"
        if step.detail:
            text += f" – {step.detail}"
        if step.state != SKIP:
            text += f" ({step.ms} ms)"
        if step.http:
            text += f"\n      {step.http}"
        return text

    # --- Draht -----------------------------------------------------------------------

    def direct(self, method: str, path: str, *, ocs: bool = False, **kwargs):
        """Ein Aufruf ueber den Weg nach aussen des Core - fuer was `Deck` und `Files` nicht koennen."""
        headers = {**({"OCS-APIRequest": "true", "Accept": "application/json"} if ocs else {}),
                   **kwargs.pop("headers", {})}
        try:
            return request(method, self.base + path, purpose=PURPOSE, auth=self.auth, raise_for_status=False,
                           timeout=20, retry=False, headers=headers, **kwargs)
        except OutboundError as error:
            raise DeckError(tr("Nextcloud nicht erreichbar: {error}", error=error)) from error

    def ocs_json(self, path: str) -> dict:
        response = self.direct("GET", path, ocs=True)
        if response.status_code >= 400:
            raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                            status=response.status_code, body=response.text)
        try:
            return (response.json() or {}).get("ocs", {}).get("data") or {}
        except ValueError as error:
            raise DeckError(tr("Nextcloud antwortet nicht mit JSON – stimmt die Adresse?"),
                            status=response.status_code, body=response.text) from error

    def propfind(self, files: Files, path: str, depth: str = "0"):
        return files._call("PROPFIND", path, content=PROPFIND_BODY, timeout=20,
                           headers={"Depth": depth, "Content-Type": "application/xml; charset=utf-8"})

    def exists(self, files: Files, path: str) -> bool | None:
        """Ordner `True`, fehlt `False` - eine Datei an dieser Stelle ist ein Fehler."""
        response = self.propfind(files, path)
        if response.status_code == 404:
            return False
        if response.status_code != 207:
            raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                            status=response.status_code, body=response.text)
        if not COLLECTION.search(response.content):
            raise Stop(tr("{path} ist eine Datei, kein Ordner.", path=path))
        return True

    # --- Der Lauf ----------------------------------------------------------------------

    def run(self) -> Result:
        try:
            self.deck = Deck.for_connection(self.connection)
            self.files = Files.for_connection(self.connection)
        except DeckError as error:
            self.step("1.1", tr("Anmeldung"), lambda: _raise(error))
            return self.result
        try:
            try:
                self.check_login()
            except Stop:
                return self.result  # ohne Anmeldung geht nichts weiter
            # Ein Abschnitt, der abbricht, haelt die anderen nicht auf.
            for section in (self.check_deck, self.check_card, self.check_webdav, self.check_attachment,
                            self.check_calendar, self.check_card_link):
                try:
                    section()
                except Stop:
                    pass
        finally:
            self.cleanup()
        return self.result

    # 1. Verbindung
    def check_login(self) -> None:
        def login():
            data = self.ocs_json("/ocs/v2.php/cloud/user?format=json")
            self.uid = str(data.get("id") or "")
            if not self.uid:
                raise Stop(tr("Die Antwort nennt keinen Benutzer."))
            if self.uid != self.user:
                self.fix(tr("Der Anmeldename „{login}“ ist nicht die uid „{uid}“: WebDAV (webdav.py) und CalDAV "
                            "bauen den Pfad aus dem Anmeldenamen – in der Verbindung die uid eintragen oder den "
                            "Pfad aus `cloud/user` nehmen.", login=self.user, uid=self.uid))
                return WARN, tr("uid {uid} – anders als der Anmeldename", uid=self.uid)
            return tr("uid {uid}", uid=self.uid)

        self.step("1.1", tr("Anmeldung (OCS cloud/user)"), login, stop=True)

        def versions():
            data = self.ocs_json("/ocs/v2.php/cloud/capabilities?format=json")
            nextcloud = str((data.get("version") or {}).get("string") or "?")
            deck = (data.get("capabilities") or {}).get("deck") or {}
            self.deck_version = str(deck.get("version") or "")
            if not self.deck_version:
                raise Stop(tr("Nextcloud {nextcloud}, aber Deck ist nicht aktiv.", nextcloud=nextcloud))
            if version_tuple(self.deck_version) < ATTACH_FROM:
                return WARN, tr("Nextcloud {nextcloud}, Deck {deck} – Anhänge an Karten erst ab Deck 1.3",
                                nextcloud=nextcloud, deck=self.deck_version)
            return tr("Nextcloud {nextcloud}, Deck {deck}", nextcloud=nextcloud, deck=self.deck_version)

        self.step("1.2", tr("Versionen (capabilities)"), versions, stop=True)

    # 2. Deck
    def check_deck(self) -> None:
        def boards():
            found = self.deck.boards()
            wanted = self.board_arg.lower()
            board = next((b for b in found if str(b["id"]) == wanted), None) or next(
                (b for b in found if b["title"].lower() == wanted), None)
            if board is None:
                names = ", ".join(f"{b['id']} {b['title']}" for b in found[:10]) or "–"
                raise Stop(tr("Board „{board}“ nicht gefunden (da: {names}).", board=self.board_arg, names=names))
            self.board_id = board["id"]
            return tr("{count} Boards, gewählt: {id} „{title}“", count=len(found), id=board["id"], title=board["title"])

        self.step("2.1", tr("Boards lesen"), boards, stop=True)

        def board():
            labels = self.deck.labels(self.board_id)
            self.stacks = self.deck.stacks(self.board_id)
            if not self.stacks:
                raise Stop(tr("Das Board hat keine Spalte – Karten brauchen eine."))
            names = ", ".join(s["title"] for s in self.stacks)
            return tr("{stacks} Spalten ({names}), {labels} Labels", stacks=len(self.stacks), names=names,
                      labels=len(labels))

        self.step("2.2", tr("Spalten und Labels"), board, stop=True)

        def fields():
            cards = [c for s in self.stacks for c in s["cards"]]
            if not cards:
                return SKIP, tr("Noch keine Karte – geprüft an der Probekarte (3.6).")
            return self.compare_fields(cards)

        self.step("2.3", tr("Felder der Karten"), fields)

    def compare_fields(self, cards: list[dict], uid: str = "") -> tuple[str, str]:
        missing = [name for name in CARD_FIELDS if any(name not in card for card in cards)]
        bad = []
        for card in cards:
            for person in card.get("assignedUsers") or []:
                if not isinstance(person, dict) or not str(((person.get("participant") or {}) or {}).get("uid") or ""):
                    bad.append(card.get("id"))
        problems = []
        if missing:
            problems.append(tr("es fehlt: {fields}", fields=", ".join(missing)))
            self.fix(tr("Deck {deck} liefert an Karten nicht {fields} – sync.py/dashboard.nextcloud lesen sie.",
                        deck=self.deck_version or "?", fields=", ".join(missing)))
        if bad:
            problems.append(tr("assignedUsers ohne participant.uid"))
            self.fix(tr("assignedUsers[].participant.uid fehlt – „nur mir“ im Dashboard (dashboard.nextcloud) anpassen."))
        if uid and not any(str(((p or {}).get("participant") or {}).get("uid") or "") == uid
                           for card in cards for p in card.get("assignedUsers") or [] if isinstance(p, dict)):
            problems.append(tr("die Zuweisung an {uid} fehlt", uid=uid))
        if problems:
            return WARN, "; ".join(problems)
        return OK, tr("{count} Karten, alle Felder da", count=len(cards))

    # 3. Karte
    def check_card(self) -> None:
        if not self.stacks:
            self.skip("3", tr("Karte"), tr("Kein Board, keine Spalte."))
            return
        first = self.stacks[0]

        def create():
            card = self.deck.create_card(self.board_id, first["id"], f"WebSuite-Probe {self.stamp}",
                                         tr("Angelegt vom Prüfprogramm der WebSuite ({token}) – kann weg.",
                                            token=self.token))
            if not isinstance(card, dict) or card.get("id") is None:
                raise Stop(tr("Die Antwort nennt keine Karte."))
            self.card = {"board": self.board_id, "stack": first["id"], "id": card["id"]}
            return tr("Karte {id} in „{stack}“", id=card["id"], stack=first["title"])

        self.step("3.1", tr("Karte anlegen"), create, stop=True)
        card_id = self.card["id"]

        def assign():
            self.deck.rest("PUT", f"/boards/{self.board_id}/stacks/{self.card['stack']}/cards/{card_id}/assignUser",
                           {"userId": self.uid})
            return tr("an {uid}", uid=self.uid)

        self.step("3.2", tr("Karte zuweisen (für assignedUsers)"), assign, critical=False)

        text = f"WebSuite-Probe {self.token}: " + tr("Kommentar aus dem Prüfprogramm")

        def comment():
            posted = self.deck.add_comment(card_id, text)
            if not posted or posted[0].get("id") is None:
                self.fix(tr("Der neue Kommentar kommt ohne id zurück – sync.py merkt ihn sich darüber (set_event_external)."))
                return WARN, tr("geschrieben, aber ohne id")
            return tr("Kommentar {id}", id=posted[0]["id"])

        self.step("3.3", tr("Kommentar schreiben (OCS)"), comment)

        def read():
            found = self.deck.comments(card_id)
            ours = next((c for c in found if str(c.get("message") or "") == text), None)
            if ours is None:
                raise Stop(tr("Der eigene Kommentar ist nicht unter den {count} gelesenen.", count=len(found)))
            missing = [name for name in COMMENT_FIELDS if name not in ours]
            if missing:
                self.fix(tr("Kommentare ohne {fields} – sync.pull_comments liest sie.", fields=", ".join(missing)))
                return WARN, tr("es fehlt: {fields}", fields=", ".join(missing))
            return tr("{count} Kommentare, der eigene ist da", count=len(found))

        self.step("3.4", tr("Kommentare lesen (OCS)"), read)

        if len(self.stacks) < 2:
            self.skip("3.5", tr("Karte verschieben"), tr("Das Board hat nur eine Spalte."))
        else:
            second = self.stacks[1]

            def move():
                self.deck.move_card(self.board_id, first["id"], card_id, second["id"])
                self.card["stack"] = second["id"]
                now = {c["id"]: s["id"] for s in self.deck.stacks(self.board_id) for c in s["cards"]}
                if now.get(card_id) != second["id"]:
                    raise Stop(tr("Deck meldet Erfolg, die Karte steht aber nicht in „{stack}“.", stack=second["title"]))
                return tr("nach „{stack}“", stack=second["title"])

            self.step("3.5", tr("Karte verschieben"), move)

        def own_fields():
            mine = [c for s in self.deck.stacks(self.board_id) for c in s["cards"] if c.get("id") == card_id]
            if not mine:
                raise Stop(tr("Die Probekarte ist im Board nicht zu sehen."))
            return self.compare_fields(mine, uid=self.uid)

        self.step("3.6", tr("Felder der Probekarte"), own_fields)

    # 4. WebDAV
    def check_webdav(self) -> None:
        files = self.files
        try:
            base = clean_folder(self.folder_arg, limit=0) if self.folder_arg else f"WebSuite-Probe-{self.token}"
            settings = DeckSettings.objects.first()  # nur lesen - die erste Konfiguration, keine neue
            sub = clean_folder(settings.attachment_folder if settings else "Inbox")
        except ValueError as error:
            self.step("4.1", tr("Ordner prüfen (PROPFIND)"), lambda: _raise(Stop(str(error))))
            return
        if not base:
            self.step("4.1", tr("Ordner prüfen (PROPFIND)"), lambda: _raise(Stop(tr("Kein Ordner."))))
            return
        self.target = "/" + "/".join(p for p in (base, sub) if p)

        def folder():
            if self.exists(files, "/" + base):
                return tr("/{path} ist da", path=base)
            return (WARN if self.folder_arg else OK), tr("/{path} fehlt – wird angelegt", path=base)

        if self.step("4.1", tr("Ordner prüfen (PROPFIND)"), folder).state == FAIL:
            return

        def make():
            levels, current = [], ""
            for part in [p for p in self.target.split("/") if p]:
                current += "/" + part
                levels.append(current)
            missing = [level for level in levels if not self.exists(files, level)]
            files.make_folders(self.target)
            self.own_folders += missing
            if not self.exists(files, self.target):
                raise Stop(tr("MKCOL gelungen, der Ordner fehlt aber."))
            if missing:
                return tr("angelegt: {folders}", folders=", ".join(missing))
            return tr("{path} gab es schon", path=self.target)

        if self.step("4.2", tr("Unterordner anlegen (MKCOL)"), make).state == FAIL:
            return

        name = file_name("WS-PROBE", f"websuite-probe-{self.token}.txt")
        content = f"WebSuite-Probe {self.stamp} {self.token}\n".encode()

        def upload():
            stored = files.put_new(self.target, name, content, "text/plain")
            self.own_files.append(stored["path"])
            self.upload = {**stored, "content": content}
            if stored["name"] != name:
                return WARN, tr("als {name} – den Namen gab es schon", name=stored["name"])
            return stored["path"]

        if self.step("4.3", tr("Datei hochladen (If-None-Match: *)"), upload).state == FAIL:
            return

        def guard():
            response = files._call("PUT", self.upload["path"], content=content, timeout=60,
                                   headers={"If-None-Match": "*", "Content-Type": "text/plain"})
            if response.status_code == 412:
                return tr("412 – nichts überschrieben")
            if response.status_code < 300:
                self.fix(tr("Nextcloud überschreibt trotz If-None-Match: * – webdav.put_new braucht eine "
                            "Prüfung vorher (PROPFIND)."))
                raise DeckError(tr("Überschrieben statt 412."), status=response.status_code, body=response.text)
            raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                            status=response.status_code, body=response.text)

        self.step("4.4", tr("Gleicher Name noch einmal → 412"), guard)

        def counter():
            stored = files.put_new(self.target, name, content, "text/plain")
            self.own_files.append(stored["path"])
            expected = numbered(name, 2)
            if stored["name"] != expected:
                return WARN, tr("als {name} statt {expected}", name=stored["name"], expected=expected)
            return stored["name"]

        self.step("4.5", tr("Zweiter Upload mit Zähler"), counter)

        def file_id():
            self.link = files.link(self.target, self.upload["file_id"])
            if not self.upload["file_id"]:
                self.fix(tr("Kein Kopf OC-FileId – der Link zeigt nur auf den Ordner (webdav.Files.link)."))
                return WARN, tr("fehlt – Link auf den Ordner: {link}", link=self.link)
            return tr("OC-FileId {id} → {link}", id=self.upload["file_id"], link=self.link)

        self.step("4.6", tr("OC-FileId und Link"), file_id)

    # 5. Anhang an die Karte
    def check_attachment(self) -> None:
        if not self.card:
            self.skip("5.1", tr("Anhang an die Karte (Deck v1.1)"), tr("Keine Probekarte."))
            return
        if not self.upload:
            self.skip("5.1", tr("Anhang an die Karte (Deck v1.1)"), tr("Keine Datei aus Schritt 4."))
            return
        name = self.upload["name"]
        attached: dict = {}

        def attach():
            try:
                answer = self.deck.attach_file(self.board_id, self.card["stack"], self.card["id"], name,
                                               self.upload["content"], "text/plain")
            except DeckError as error:
                # Wie `sync.send_attachment`: so ein Fehler bliebe in der Warteschlange und kaeme wieder.
                if error.status is None or error.status in (401, 403) or error.status >= 500:
                    self.fix(tr("Deck nimmt Anhänge mit {status} nicht – send_attachment wiederholt das endlos.",
                                status=error.status or "–"))
                    raise
                self.fix(tr("Deck nimmt Anhänge nicht ({status}) – im Betrieb nur der Kommentar mit Link.",
                            status=error.status))
                step_http = f"HTTP {error.status}" + (f": {self.short(error.body)}" if error.body else "")
                return WARN, tr("abgelehnt ({http}) – Rückfall: Kommentar mit Link", http=step_http)
            attached.update(answer if isinstance(answer, dict) else {})
            extended = attached.get("extendedData") or {}
            path = str(extended.get("path") or "") if isinstance(extended, dict) else ""
            attached["path"] = path
            return tr("Anhang {id}, Typ {type}", id=attached.get("id", "?"), type=attached.get("type", "?"))

        step = self.step("5.1", tr("Anhang an die Karte (Deck v1.1)"), attach)

        if step.state == OK:
            def in_deck_folder():
                path = attached.get("path") or f"/Deck/{name}"
                path = "/" + path.lstrip("/")
                response = self.propfind(self.files, path)
                if response.status_code == 207:
                    if self.token in path:
                        self.own_files.append(path)
                    return tr("Deck legt die Datei unter {path} ab", path=path)
                if response.status_code == 404:
                    return WARN, tr("nicht unter {path} – Deck legt sie woanders ab", path=path)
                raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                                status=response.status_code, body=response.text)

            self.step("5.2", tr("Kopie im Ordner „Deck“"), in_deck_folder, critical=False)

        def fallback():
            where = self.link or tr("nur in der WebSuite, am Ticket {number}", number="WS-PROBE")
            text = f"{ATTACHMENT_PREFIX} {name} – {where}"
            self.deck.add_comment(self.card["id"], text)
            found = [str(c.get("message") or "") for c in self.deck.comments(self.card["id"])]
            if text not in found:
                raise Stop(tr("Der Kommentar mit Link ist nicht zu lesen."))
            return tr("gelesen, mit Link; der Abgleich überspringt ihn ({prefix})", prefix=ATTACHMENT_PREFIX)

        self.step("5.3", tr("Rückfall-Kommentar mit Link"), fallback)

    # 6. Kalender
    def check_calendar(self) -> None:
        home = f"/remote.php/dav/calendars/{quote(self.uid or self.user, safe='')}/"
        prefix = urlsplit(self.base).path.rstrip("/")
        found: list[str] = []

        def calendars():
            response = self.direct("PROPFIND", home, content=CAL_PROPFIND,
                                headers={"Depth": "1", "Content-Type": "application/xml; charset=utf-8"})
            if response.status_code != 207:
                raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                                status=response.status_code, body=response.text)
            for block in RESPONSE.split(response.content)[1:]:
                href = HREF.search(block)
                if href and CALENDAR.search(block):
                    found.append(href.group(1).decode("utf-8", "replace").strip())
            if not found:
                return WARN, tr("keine Kalender")
            return tr("{count} Kalender", count=len(found))

        if self.step("6.1", tr("Kalender (PROPFIND)"), calendars, critical=False).state == FAIL:
            self.fix(tr("CalDAV nicht erreichbar – dashboard.calendar zeigt keine Termine."))
            return

        today = timezone.localdate()
        start = today.replace(day=1)
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)

        def events():
            count = 0
            body = CAL_QUERY.format(start=start.strftime("%Y%m%dT000000Z"), end=end.strftime("%Y%m%dT000000Z"))
            for href in found:
                path = href[len(prefix):] if prefix and href.startswith(prefix) else href
                if not path.startswith("/remote.php/dav/calendars/") or ".." in path:
                    raise Stop(tr("Unerwarteter Pfad eines Kalenders."))
                response = self.direct("REPORT", path, content=body.encode(),
                                    headers={"Depth": "1", "Content-Type": "application/xml; charset=utf-8"})
                if response.status_code != 207:
                    raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                                    status=response.status_code, body=response.text)
                count += response.content.count(b"BEGIN:VEVENT")
            return tr("{count} Termine im {month}", count=count, month=start.strftime("%m/%Y"))

        if found:
            self.step("6.2", tr("Termine des Monats (REPORT mit expand)"), events, critical=False)

    # 7. Kartenlink
    def check_card_link(self) -> None:
        if not self.card:
            self.skip("7.1", tr("Kartenlink"), tr("Keine Probekarte."))
            return
        path = f"/index.php/apps/deck/board/{self.board_id}/card/{self.card['id']}"

        def link():
            response = self.direct("HEAD", path)
            if response.status_code == 405:
                response = self.direct("GET", path)
            status = response.status_code
            if status < 300:
                return tr("{status} – {url}", status=status, url=self.base + path)
            if status < 400:
                target = urlsplit(response.headers.get("location", "")).path
                return WARN, tr("{status} → {target} (im Browser nach der Anmeldung die Karte)", status=status,
                                target=target or "?")
            self.fix(tr("Der Kartenlink /index.php/apps/deck/board/…/card/… geht nicht – dashboard.nextcloud "
                        "(card_url) anpassen."))
            raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=status), status=status,
                            body=response.text)

        self.step("7.1", tr("Kartenlink (HEAD/GET)"), link, critical=False)

    # 8. Aufraeumen
    def cleanup(self) -> None:
        if self.keep:
            kept = [tr("Karte {id}", id=self.card["id"])] if self.card else []
            self.skip("8", tr("Aufräumen"), tr("--behalten: bleibt stehen: {what}",
                                               what=", ".join(kept + self.own_files + self.own_folders) or "–"))
            return
        if self.card:
            card = self.card

            def remove_card():
                where = f"/boards/{card['board']}/stacks/{card['stack']}/cards/{card['id']}"
                try:
                    self.deck.rest("DELETE", where)
                except DeckError:
                    self.deck.rest("PUT", where + "/archive")
                    return WARN, tr("Karte {id} archiviert statt gelöscht", id=card["id"])
                return tr("Karte {id} gelöscht", id=card["id"])

            self.step("8.1", tr("Probekarte löschen"), remove_card, critical=False)
        if self.own_files:
            def remove_files():
                gone = []
                for path in self.own_files:
                    response = self.files._call("DELETE", path, timeout=20)
                    if response.status_code not in (200, 204, 404):
                        raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code),
                                        status=response.status_code, body=response.text)
                    gone.append(path)
                return tr("gelöscht: {files}", files=", ".join(gone))

            self.step("8.2", tr("Testdateien löschen"), remove_files, critical=False)
        if self.own_folders:
            def remove_folders():
                gone, kept = [], []
                for path in sorted(self.own_folders, key=lambda p: p.count("/"), reverse=True):
                    response = self.propfind(self.files, path, depth="1")
                    if response.status_code != 207 or len(RESPONSE.findall(response.content)) != 1:
                        kept.append(path)  # nicht leer (oder nicht lesbar): bleibt
                        continue
                    deleted = self.files._call("DELETE", path, timeout=20)
                    (gone if deleted.status_code in (200, 204, 404) else kept).append(path)
                if kept:
                    return WARN, tr("gelöscht: {gone}; bleibt (nicht leer): {kept}", gone=", ".join(gone) or "–",
                                    kept=", ".join(kept))
                return tr("gelöscht: {folders}", folders=", ".join(gone))

            self.step("8.3", tr("Angelegte Ordner löschen (nur leer)"), remove_folders, critical=False)
