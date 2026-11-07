"""
Deck-Aufgaben - die Karten eines Boards aus Nextcloud Deck, nur lesend.

Ueber die Verbindung `nextcloud` (Einstellungen → Verbindungen): Adresse, Benutzer und
App-Passwort stehen dort, das Passwort verlaesst den Server nie. Die Adresse traegt ein
Administrator ein; sie darf deshalb im eigenen Netz liegen (kein `public_only`), wie bei den
anderen Anbindungen an Nextcloud. Vom Browser kommen nur die Kennung der Verbindung und die
Nummer des Boards - nie eine Adresse oder ein Pfad.

Gelesen wird `GET /boards` und `GET /boards/{id}/stacks` (Deck-API v1.0, `docs/API.md` im
Repository von Deck); die Spalten kommen 60 Sekunden aus dem Zwischenspeicher, die Boards fuenf
Minuten. Gefiltert (Spalten, „nur mir“, Anzahl) wird danach, am Server.

**Wer sieht welches Board?** Die Verbindung liest mit den Zugangsdaten eines Benutzers der
Nextcloud. Administratoren sehen alle Boards; Konten ohne Adminrecht nur die, die ein Administrator
freigibt (`GET/PUT /settings`, `DeckSharing`) - ohne Freigabe keines.
"""

from __future__ import annotations

import hashlib

from django.core.cache import cache
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request
from core.backend.platform import connections
from core.backend.platform.models import Connection

from .models import DeckSharing

router = Router(auth=django_auth)

BOARDS_CACHE = 5 * 60
STACKS_CACHE = 60
MAX_LIMIT = 50
MAX_SHARED = 200


class NextcloudError(Exception):
    pass


def _key(*parts) -> str:
    return "dashboard.nextcloud:" + hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def base_url(connection: Connection) -> str:
    return (connection.url or "").strip().rstrip("/")


def deck_get(connection: Connection, path: str):
    user = str((connection.options or {}).get("username") or "")
    if not user or not connection.secret or not base_url(connection):
        raise NextcloudError(tr("Benutzer oder App-Passwort fehlt in der Verbindung."))
    try:
        response = request("GET", f"{base_url(connection)}/index.php/apps/deck/api/v1.0{path}",
                           purpose="dashboard.nextcloud", auth=(user, connection.secret), timeout=15,
                           headers={"OCS-APIRequest": "true", "Accept": "application/json"},
                           raise_for_status=False)
    except OutboundError as error:
        raise NextcloudError(tr("Nextcloud nicht erreichbar: {error}", error=error)) from error
    if response.status_code in (401, 403):
        raise NextcloudError(tr("Nextcloud lehnt den Zugang ab – Benutzer oder App-Passwort prüfen."))
    if response.status_code == 404:
        raise NextcloudError(tr("In Deck nicht gefunden – ist Deck installiert, gibt es das Board noch?"))
    if response.status_code >= 400:
        raise NextcloudError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code))
    try:
        return response.json()
    except ValueError as error:
        raise NextcloudError(tr("Nextcloud antwortet nicht mit JSON – stimmt die Adresse?")) from error


def boards_of(connection: Connection) -> list[dict]:
    key = _key("boards", connection.pk, connection.updated_at)
    if (hit := cache.get(key)) is not None:
        return hit
    boards = [
        {"id": int(b["id"]), "title": str(b.get("title") or "")[:120]}
        for b in deck_get(connection, "/boards") or []
        if isinstance(b, dict) and b.get("id") is not None and not b.get("archived") and not b.get("deletedAt")
    ]
    cache.set(key, boards, BOARDS_CACHE)
    return boards


def stacks_of(connection: Connection, board: int) -> list[dict]:
    key = _key("stacks", connection.pk, connection.updated_at, board)
    if (hit := cache.get(key)) is not None:
        return hit
    stacks = []
    for stack in deck_get(connection, f"/boards/{board}/stacks") or []:
        if not isinstance(stack, dict) or stack.get("deletedAt"):
            continue
        cards = []
        for card in stack.get("cards") or []:
            if not isinstance(card, dict) or card.get("deletedAt") or card.get("archived") or card.get("done"):
                continue
            cards.append({
                "id": int(card["id"]),
                "title": str(card.get("title") or "")[:300],
                "due": card.get("duedate") or None,
                "order": card.get("order") or 0,
                "assigned": [
                    {"uid": str(p.get("uid") or ""), "name": str(p.get("displayname") or p.get("uid") or "")}
                    for a in card.get("assignedUsers") or [] if isinstance(a, dict)
                    for p in [a.get("participant") or {}] if isinstance(p, dict) and p.get("uid")
                ],
                "labels": [
                    {"title": str(label.get("title") or ""), "color": str(label.get("color") or "")[:6]}
                    for label in card.get("labels") or [] if isinstance(label, dict)
                ],
            })
        stacks.append({"id": int(stack["id"]), "title": str(stack.get("title") or "")[:120],
                       "order": stack.get("order") or 0, "cards": cards})
    stacks.sort(key=lambda s: s["order"])
    cache.set(key, stacks, STACKS_CACHE)
    return stacks


def nextcloud_connections() -> list[Connection]:
    return list(Connection.objects.filter(kind="nextcloud").order_by("label"))


def parse_board(value: str) -> tuple[Connection, int]:
    """`<verbindung>:<board>` aus der Auswahl - beides wird hier geprueft."""
    connection_id, _, board = (value or "").partition(":")
    connection = connections.get(connection_id, kind="nextcloud")
    if connection is None or not board.isdigit():
        raise HttpError(400, tr("Erst ein Board wählen."))
    return connection, int(board)


def _shared_only(request) -> set[str] | None:
    """`None` fuer Administratoren (alle Boards), sonst die freigegebenen."""
    return None if request.user.is_staff else DeckSharing.values()


@router.get("/boards")
def boards(request):
    """Die Boards aller Nextcloud-Verbindungen fuer die Auswahl im Widget - ohne Adminrecht nur freigegebene."""
    shared = _shared_only(request)
    out, failed = [], []
    for connection in nextcloud_connections():
        if shared is not None and not any(v.startswith(f"{connection.pk}:") for v in shared):
            continue  # ohne Freigabe fragt der Server diese Nextcloud gar nicht erst
        try:
            out += [{"value": f"{connection.pk}:{b['id']}", "label": b["title"], "connection": connection.label}
                    for b in boards_of(connection)
                    if shared is None or f"{connection.pk}:{b['id']}" in shared]
        except NextcloudError as error:
            failed.append({"connection": connection.label, "error": str(error) if shared is None else ""})
    return {"boards": out, "failed": failed}


@router.get("/settings")
def get_settings(request):
    _require_admin(request)
    return {"shared": DeckSharing.load().shared}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    """Welche Boards alle Konten sehen - `<verbindung>:<board>` je Eintrag."""
    _require_admin(request)
    values = body.get("shared")
    if not isinstance(values, list) or len(values) > MAX_SHARED:
        raise HttpError(400, tr("Die Freigabe ist eine Liste von Boards."))
    clean = []
    for value in values:
        connection_id, _, board = str(value).partition(":")
        if not board.isdigit() or connections.get(connection_id, kind="nextcloud") is None:
            raise HttpError(400, tr("Dieses Board gibt es nicht."))
        clean.append(f"{connection_id}:{int(board)}")
    sharing = DeckSharing.load()
    sharing.shared = list(dict.fromkeys(clean))
    sharing.save()
    return {"shared": sharing.shared}


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das dürfen nur Administratoren."))


def card_url(connection: Connection, board: int, card: int) -> str:
    return f"{base_url(connection)}/index.php/apps/deck/board/{board}/card/{card}"


@router.get("/cards")
def cards(request, board: str = "", stacks: str = "", mine: bool = False, user: str = "", limit: int = 10):
    """
    Die Karten eines Boards: offen, nicht archiviert, nach Faelligkeit (ohne Datum zuletzt).

    `stacks`: Namen der Spalten, mit Komma - leer heisst alle. `mine`: nur die dem Benutzer
    `user` zugewiesenen; ohne `user` der Anmeldename dieses Kontos (bei Anmeldung ueber Libre
    Workspace derselbe wie in Nextcloud).
    """
    connection, board_id = parse_board(board)
    shared = _shared_only(request)
    if shared is not None and f"{connection.pk}:{board_id}" not in shared:
        raise HttpError(403, tr("Dieses Board hat ein Administrator nicht freigegeben."))
    limit = max(1, min(limit, MAX_LIMIT))
    try:
        found = stacks_of(connection, board_id)
        title = next((b["title"] for b in boards_of(connection) if b["id"] == board_id), "")
    except NextcloudError as error:
        # Einzelheiten zur Verbindung (Host, Grund) nur für Administratoren - wie in `boards`.
        raise HttpError(502, str(error) if shared is None else tr("Nextcloud ist gerade nicht erreichbar.")) from error
    wanted = {s.strip().lower() for s in stacks.split(",") if s.strip()}
    who = (user.strip() or request.user.get_username()).lower()
    picked = []
    for stack in found:
        if wanted and stack["title"].lower() not in wanted:
            continue
        for card in stack["cards"]:
            if mine and who not in {a["uid"].lower() for a in card["assigned"]}:
                continue
            picked.append({**card, "stack": stack["title"], "url": card_url(connection, board_id, card["id"])})
    picked.sort(key=lambda c: (c["due"] is None, c["due"] or "", c["order"]))
    return {
        "board": {"title": title, "url": f"{base_url(connection)}/index.php/apps/deck/board/{board_id}"},
        "total": len(picked),
        "cards": [{k: v for k, v in c.items() if k != "order"} for c in picked[:limit]],
        "user": who if mine else "",
    }


def check_connection(connection) -> dict:
    """Die Pruefung unter Einstellungen → Verbindungen: liest die Boards."""
    try:
        found = deck_get(connection, "/boards") or []
    except NextcloudError as error:
        return {"ok": False, "detail": str(error), "extra": {}}
    return {"ok": True, "detail": tr("{count} Boards in Deck.", count=len(found)), "extra": {}}
