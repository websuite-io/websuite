"""
Der Draht zu Nextcloud Deck fuer die Projekte (Deck-API v1.0, `docs/API.md` im Repository von Deck):
`GET /boards` zum Waehlen, die Adresse eines Boards oder einer Karte zum Oeffnen
(`/index.php/apps/deck/board/{id}[/card/{c}]`, wie beim Dashboard; `index.php` davor, damit es auch ohne
schoene Adressen geht), und fuer den Abgleich (0.2, `sync.py`) die Klasse `Board`: Stacks lesen und anlegen,
Karten anlegen, aendern, verschieben, erledigen und archivieren.

**Erledigt** kennt Deck auf zwei Arten: seit Deck 1.12 hat eine Karte das Feld `done` (Zeitpunkt oder
`null`) - dann setzt der Abgleich es mit dem Aendern der Karte; aeltere Versionen kennen nur „archiviert“
(`PUT …/archive`, `…/unarchive`). Welche Art gilt, sagt die Karte selbst (ob sie `done` mitbringt).

**Zeitgrenzen und Wiederholung:** jede Anfrage hat eine Zeitgrenze (`timeout`); lesende wiederholt der Core
bei Netzfehlern und 502/503/504 (`outbound.request`), schreibende nie - eine Karte soll nicht doppelt
entstehen; sie wiederholt die Warteschlange des Abgleichs.

Ueber eine Verbindung der Art `nextcloud` (Einstellungen → Verbindungen) - dieselbe wie fuer Ordner und
Tickets; Adresse, Benutzer und App-Passwort stehen dort, das Passwort verlaesst den Server nie. Vom Browser
kommen nur die Kennung der Verbindung und die Nummer des Boards, nie eine Adresse.
"""

from __future__ import annotations

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request
from core.backend.platform import connections
from core.backend.platform.models import Connection

MODULE = "projekte.deck"
KIND = "nextcloud"


class DeckError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann - ohne Antwort oder Pfad des Servers."""


def base_url(connection: Connection) -> str:
    return (connection.url or "").strip().rstrip("/")


def default_connection() -> Connection | None:
    return Connection.objects.filter(kind=KIND).order_by("created_at").first()


def connection_for(connection_id: str = "") -> Connection | None:
    """Die gewaehlte Verbindung der Art `nextcloud` - leer: die erste."""
    return connections.get(connection_id, KIND) if connection_id else default_connection()


def choices() -> list[dict]:
    return [{"id": str(c.id), "label": c.label} for c in Connection.objects.filter(kind=KIND).order_by("created_at")]


def board_url(connection: Connection, board_id: int) -> str:
    return f"{base_url(connection)}/index.php/apps/deck/board/{int(board_id)}"


def card_url(connection: Connection, board_id: int, card_id: int) -> str:
    """Direkt auf die Karte - Deck oeffnet das Board mit der Karte in der Seitenleiste."""
    return f"{board_url(connection, board_id)}/card/{int(card_id)}"


def boards(connection: Connection) -> list[dict]:
    """Die Boards des Benutzers der Verbindung, ohne archivierte und geloeschte, nach Name."""
    user = str((connection.options or {}).get("username") or "")
    if not user or not connection.secret or not base_url(connection):
        raise DeckError(tr("Benutzer oder App-Passwort fehlt in der Verbindung."))
    try:
        response = request("GET", f"{base_url(connection)}/index.php/apps/deck/api/v1.0/boards", purpose=MODULE,
                           auth=(user, connection.secret), timeout=15, raise_for_status=False,
                           headers={"OCS-APIRequest": "true", "Accept": "application/json"})
    except OutboundError as error:
        raise DeckError(tr("Nextcloud nicht erreichbar: {error}", error=error)) from error
    if response.status_code in (401, 403):
        raise DeckError(tr("Nextcloud lehnt den Zugang ab – Benutzer oder App-Passwort prüfen."))
    if response.status_code == 404:
        raise DeckError(tr("Deck nicht gefunden – ist es in Nextcloud installiert?"))
    if response.status_code >= 400:
        raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code))
    try:
        rows = response.json()
    except ValueError as error:
        raise DeckError(tr("Nextcloud antwortet nicht mit JSON – stimmt die Adresse?")) from error
    found = [
        {"id": int(b["id"]), "title": str(b.get("title") or "")[:200]}
        for b in (rows if isinstance(rows, list) else [])
        if isinstance(b, dict) and str(b.get("id", "")).isdigit() and not b.get("archived") and not b.get("deletedAt")
    ]
    return sorted(found, key=lambda b: b["title"].lower())


def check_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `nextcloud` (Einstellungen → Verbindungen): listet die Boards."""
    try:
        found = boards(connection)
    except DeckError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": f"Deck: {len(found)} Boards"}


def connection_in_use(connection) -> list[str]:
    from .models import ProjectBoard

    used = ProjectBoard.objects.filter(connection_id=str(connection.id)).exists()
    if not used and ProjectBoard.objects.filter(connection_id="").exists():
        first = default_connection()
        used = first is not None and first.pk == connection.pk
    return ["projekte.deck.connection.usedBy"] if used else []


# --- Abgleich (0.2) -------------------------------------------------------------------------------


def _human(status: int) -> str:
    if status in (401, 403):
        return tr("Nextcloud lehnt den Zugang ab – Benutzer oder App-Passwort prüfen.")
    if status == 404:
        return tr("In Deck nicht gefunden – gibt es Board und Karte noch?")
    return tr("Nextcloud antwortet mit {status_code}.", status_code=status)


class DeckApiError(DeckError):
    """Wie `DeckError`, mit dem Status der Antwort (`None`: keine Antwort - Netz, Zeitgrenze)."""

    def __init__(self, message: str, *, status: int | None = None):
        super().__init__(message)
        self.status = status


class Board:
    """
    Ein Board ueber eine Verbindung - nur die Aufrufe, die der Abgleich braucht. Fehler sind `DeckApiError`
    mit einem Satz fuer Menschen, nie mit der Antwort oder einem Pfad von Nextcloud.
    """

    def __init__(self, connection: Connection, board_id: int, *, timeout: float = 20):
        self.user = str((connection.options or {}).get("username") or "")
        self.secret = connection.secret or ""
        self.base = base_url(connection)
        if not self.user or not self.secret or not self.base:
            raise DeckApiError(tr("Benutzer oder App-Passwort fehlt in der Verbindung."))
        self.board_id = int(board_id)
        self.timeout = timeout

    def _call(self, method: str, path: str, body=None):
        url = f"{self.base}/index.php/apps/deck/api/v1.0/boards/{self.board_id}{path}"
        try:
            response = request(method, url, purpose=MODULE, auth=(self.user, self.secret), json=body,
                               timeout=self.timeout, raise_for_status=False,
                               headers={"OCS-APIRequest": "true", "Accept": "application/json"})
        except OutboundError as error:
            raise DeckApiError(tr("Nextcloud nicht erreichbar: {error}", error=error)) from error
        if response.status_code >= 400:
            raise DeckApiError(_human(response.status_code), status=response.status_code)
        try:
            return response.json()
        except ValueError as error:
            raise DeckApiError(tr("Nextcloud antwortet nicht mit JSON – stimmt die Adresse?"),
                               status=response.status_code) from error

    # --- Lesen ---

    def stacks(self, *, archived: bool = False) -> list[dict]:
        """Die Stacks mit ihren Karten (ohne geloeschte) - mit `archived` die archivierten Karten."""
        rows = self._call("GET", "/stacks/archived" if archived else "/stacks")
        out = []
        for stack in rows if isinstance(rows, list) else []:
            if not isinstance(stack, dict) or stack.get("deletedAt") or not str(stack.get("id", "")).isdigit():
                continue
            cards = [c for c in stack.get("cards") or [] if isinstance(c, dict) and str(c.get("id", "")).isdigit()
                     and not c.get("deletedAt")]
            out.append({"id": int(stack["id"]), "title": str(stack.get("title") or ""),
                        "order": stack.get("order") or 0, "cards": cards})
        return out

    def card(self, stack_id: int, card_id: int) -> dict:
        found = self._call("GET", f"/stacks/{int(stack_id)}/cards/{int(card_id)}")
        if not isinstance(found, dict) or found.get("deletedAt"):
            raise DeckApiError(_human(404), status=404)
        return found

    # --- Schreiben ---

    def create_stack(self, title: str, order: int = 999) -> dict:
        return self._call("POST", "/stacks", {"title": title[:100], "order": order}) or {}

    def rename_stack(self, stack_id: int, title: str, order: int) -> dict:
        return self._call("PUT", f"/stacks/{int(stack_id)}", {"title": title[:100], "order": order}) or {}

    def create_card(self, stack_id: int, values: dict) -> dict:
        body = {"title": values["title"][:255], "type": "plain", "order": 999,
                "description": values.get("description") or "", "duedate": values.get("duedate")}
        return self._call("POST", f"/stacks/{int(stack_id)}/cards", body) or {}

    def update_card(self, stack_id: int, card: dict, values: dict) -> dict:
        """Titel, Beschreibung, Frist (und `done`, wenn die Karte es kennt) - der Rest bleibt wie in Deck."""
        body = {"title": values["title"][:255], "type": card.get("type") or "plain", "owner": owner_of(card) or self.user,
                "description": values.get("description") or "", "order": card.get("order") or 0,
                "duedate": values.get("duedate")}
        if "done" in values:
            body["done"] = values["done"]
        return self._call("PUT", f"/stacks/{int(stack_id)}/cards/{int(card['id'])}", body) or {}

    def move_card(self, from_stack: int, card_id: int, to_stack: int) -> None:
        self._call("PUT", f"/stacks/{int(from_stack)}/cards/{int(card_id)}/reorder", {"order": 999, "stackId": int(to_stack)})

    def archive_card(self, stack_id: int, card_id: int, archived: bool = True) -> dict:
        action = "archive" if archived else "unarchive"
        return self._call("PUT", f"/stacks/{int(stack_id)}/cards/{int(card_id)}/{action}") or {}


def owner_of(card: dict) -> str:
    owner = card.get("owner")
    if isinstance(owner, dict):
        return str(owner.get("uid") or owner.get("primaryKey") or "")
    return str(owner or "")


def knows_done(card: dict) -> bool:
    """Kennt dieses Deck „erledigt“ (`done`, seit Deck 1.12)? Sonst gilt archiviert als erledigt."""
    return "done" in card


def card_done(card: dict) -> bool:
    return bool(card.get("done")) or bool(card.get("archived"))


def modified(card: dict) -> int:
    """Wann die Karte zuletzt geaendert wurde (Unix-Sekunden, `lastModified`) - 0, wenn Deck es nicht sagt."""
    try:
        return int(card.get("lastModified") or 0)
    except (TypeError, ValueError):
        return 0
