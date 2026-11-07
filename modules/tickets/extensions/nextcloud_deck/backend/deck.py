"""
Der Draht zu Nextcloud Deck - geprueft gegen `docs/API.md` im Repository von Deck.

- REST unter `/index.php/apps/deck/api/v1.0`: `GET /boards`, `GET /boards/{id}` (mit `labels`),
  `GET /boards/{id}/stacks` (Spalten mit ihren Karten), `POST …/stacks/{s}/cards`,
  `PUT …/cards/{c}/assignLabel`, `PUT …/cards/{c}/reorder` (in eine andere Spalte),
  `POST /boards/{id}/labels`.
- Kommentare ueber OCS unter `/ocs/v2.php/apps/deck/api/v1.0/cards/{c}/comments` - Antwort in
  `ocs.data`, je Kommentar hoechstens 1000 Zeichen.
- Anhaenge (Deck 0.2) ueber REST **v1.1**: `POST /index.php/apps/deck/api/v1.1/boards/{b}/stacks/{s}/
  cards/{c}/attachments` als `multipart/form-data` mit `type=file` und `file` - Deck legt die Datei in
  den Ordner „Deck“ des Benutzers und teilt sie mit der Karte. (v1.0 kennt nur `deck_file`, im
  Speicher der App; `file` gibt es seit Deck 1.3, Nextcloud 21.)

Jede Anfrage braucht `OCS-APIRequest: true`; angemeldet wird mit Benutzer und App-Passwort.
"""

from __future__ import annotations

from core.backend.outbound import OutboundError, request
from core.backend.i18n import tr

MAX_COMMENT = 1000


class DeckError(Exception):
    """
    Eine Meldung, die man einem Menschen zeigen kann - `status`: die Antwort von Nextcloud, wenn es eine
    gab; `body`: ihr Anfang (fuer das Pruefprogramm `nextcloud_probe`, nie fuer Kunden).
    """

    def __init__(self, message: str, *, status: int | None = None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body[:500]


class Deck:
    def __init__(self, url: str, username: str, password: str):
        self.base = url.strip().rstrip("/")
        self.auth = (username, password)
        if not username or not password:
            raise DeckError(tr("Benutzer oder App-Passwort fehlt in der Verbindung."))

    @classmethod
    def for_connection(cls, connection) -> "Deck":
        return cls(connection.url, str((connection.options or {}).get("username") or ""), connection.secret or "")

    def _call(self, method: str, url: str, body=None, *, files=None, data=None, timeout: float = 20):
        try:
            response = request(method, url, purpose="tickets.nextcloud_deck", auth=self.auth,
                               json=body if files is None else None, files=files, data=data,
                               headers={"OCS-APIRequest": "true", "Accept": "application/json"},
                               raise_for_status=False, timeout=timeout, retry=method == "GET")
        except OutboundError as error:
            raise DeckError(tr("Nextcloud nicht erreichbar: {error}", error=error)) from error
        status = response.status_code
        body = response.text[:500]
        if status in (401, 403):
            raise DeckError(tr("Nextcloud lehnt den Zugang ab – Benutzer oder App-Passwort prüfen."), status=status,
                            body=body)
        if status == 404:
            raise DeckError(tr("In Deck nicht gefunden – ist Deck installiert, gibt es das Board noch?"), status=status,
                            body=body)
        if status >= 400:
            raise DeckError(tr("Nextcloud antwortet mit {status_code}.", status_code=status), status=status, body=body)
        try:
            return response.json()
        except ValueError as error:
            raise DeckError(tr("Nextcloud antwortet nicht mit JSON – stimmt die Adresse?"), status=status,
                            body=body) from error

    def rest(self, method: str, path: str, body=None):
        return self._call(method, f"{self.base}/index.php/apps/deck/api/v1.0{path}", body)

    def ocs(self, method: str, path: str, body=None):
        data = self._call(method, f"{self.base}/ocs/v2.php/apps/deck/api/v1.0{path}", body)
        return (data or {}).get("ocs", {}).get("data")

    # --- Lesen -----------------------------------------------------------------

    def boards(self) -> list[dict]:
        return [{"id": b["id"], "title": b.get("title") or ""} for b in self.rest("GET", "/boards") or []
                if isinstance(b, dict) and b.get("id") is not None and not b.get("archived") and not b.get("deletedAt")]

    def labels(self, board_id: int) -> list[dict]:
        board = self.rest("GET", f"/boards/{board_id}") or {}
        return [{"id": label["id"], "title": label.get("title") or "", "color": label.get("color") or ""}
                for label in board.get("labels") or [] if isinstance(label, dict) and label.get("id") is not None]

    def stacks(self, board_id: int) -> list[dict]:
        """Die Spalten mit ihren Karten, in der Reihenfolge des Boards."""
        out = []
        for stack in self.rest("GET", f"/boards/{board_id}/stacks") or []:
            if not isinstance(stack, dict) or stack.get("deletedAt"):
                continue
            cards = [card for card in stack.get("cards") or [] if isinstance(card, dict) and not card.get("deletedAt")]
            out.append({"id": stack["id"], "title": stack.get("title") or "", "order": stack.get("order") or 0,
                        "cards": cards})
        return sorted(out, key=lambda s: s["order"])

    def comments(self, card_id: int) -> list[dict]:
        found, offset = [], 0
        while True:
            page = self.ocs("GET", f"/cards/{card_id}/comments?limit=100&offset={offset}") or []
            found += [c for c in page if isinstance(c, dict)]
            if len(page) < 100:
                return found
            offset += 100

    # --- Schreiben ---------------------------------------------------------------

    def create_card(self, board_id: int, stack_id: int, title: str, description: str) -> dict:
        return self.rest("POST", f"/boards/{board_id}/stacks/{stack_id}/cards",
                         {"title": title[:255], "type": "plain", "order": 999, "description": description})

    def assign_label(self, board_id: int, stack_id: int, card_id: int, label_id: int) -> None:
        self.rest("PUT", f"/boards/{board_id}/stacks/{stack_id}/cards/{card_id}/assignLabel", {"labelId": label_id})

    def move_card(self, board_id: int, from_stack: int, card_id: int, to_stack: int) -> None:
        self.rest("PUT", f"/boards/{board_id}/stacks/{from_stack}/cards/{card_id}/reorder",
                  {"order": 0, "stackId": to_stack})

    def create_label(self, board_id: int, title: str, color: str = "0082c9") -> dict:
        return self.rest("POST", f"/boards/{board_id}/labels", {"title": title[:100], "color": color})

    def attach_file(self, board_id: int, stack_id: int, card_id: int, name: str, content: bytes,
                    content_type: str = "application/octet-stream") -> dict:
        """Eine Datei an die Karte (API v1.1, `type=file`) - die Antwort ist der Anhang in Deck."""
        url = f"{self.base}/index.php/apps/deck/api/v1.1/boards/{board_id}/stacks/{stack_id}/cards/{card_id}/attachments"
        return self._call("POST", url, files={"file": (name, content, content_type)}, data={"type": "file"},
                          timeout=120) or {}

    def add_comment(self, card_id: int, message: str) -> list[dict]:
        """Ein Kommentar - laengere Texte in Stuecken zu hoechstens 1000 Zeichen."""
        parts = split(message)
        return [self.ocs("POST", f"/cards/{card_id}/comments", {"message": part}) or {} for part in parts]


def split(text: str, limit: int = MAX_COMMENT) -> list[str]:
    """In Stuecke, moeglichst an Absatz oder Leerzeichen."""
    text = text.strip()
    parts = []
    while len(text) > limit:
        cut = max(text.rfind("\n", 0, limit), text.rfind(" ", 0, limit))
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    return parts + ([text] if text else [])


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `nextcloud` (Einstellungen → Verbindungen): listet die Boards."""
    try:
        boards = Deck.for_connection(connection).boards()
    except DeckError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": f"Deck: {len(boards)} Boards", "extra": {"boards": boards}}
