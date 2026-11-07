"""
`/api/projekte/deck` - das Deck-Board eines Projekts.

- `GET /projects/{id}`: das verknuepfte Board (Name, Adresse zum Oeffnen) oder `null`, dazu `can_edit`.
- `GET /boards?connection_id=`: die Verbindungen der Art `nextcloud` und die Boards der gewaehlten (live).
- `PUT /projects/{id}` `{"connection_id", "board_id"}`: verknuepfen; `board_id` leer loest.
- `GET /settings`, `PUT /settings` `{"enabled"}`, `POST /settings/sync` (0.2): der Schalter „Aufgaben mit
  Karten abgleichen“, sein Stand, „Jetzt abgleichen“ - nur Administratoren; einschalten heisst Daten nach
  aussen, darum mit frischer Anmeldung.

Zum Projekt gehoeren seit 0.2 die Adressen der Karten (`cards`, Aufgabe → Adresse) - „In Deck öffnen“ an der
Aufgabe springt direkt auf ihre Karte. Nur Aufgaben, die nicht im Papierkorb liegen, und Karten, die es gibt.

**Wer darf das?** Lesen jedes Konto, das das Projekt sieht - gesucht ueber `base_queryset`, derselbe Weg wie
`/api/db` (Unternehmen, Papierkorb, Tuer). Waehlen und verknuepfen nur Administratoren mit Schreibrecht am
Projekt: die Verbindung sieht alle Boards ihres Benutzers, und deren Namen gehen nicht an jedes Konto (wie
beim Ordner des Kunden, `crm.nextcloud`). Ein Board wird nur verknuepft, wenn Deck es gerade nennt; die
Adresse baut der Server aus der Verbindung. Die Tuer (`module_gate`) laesst nur durch, solange
`projekte.deck` an ist. Nur mit Sitzung (`session_only`), nie mit einem Schluessel.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database.db_api import base_queryset, check_access
from core.backend.i18n import tr
from core.backend.platform import schedules
from core.backend.registry import TABLES

from . import deck
from .models import CardLink, Outbox, ProjectBoard, SyncSettings

router = Router(auth=django_auth)


def _admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das dürfen nur Administratoren."))


def _project(request, project_id: str, *, write: bool = False):
    spec = TABLES["projekte_projects"]
    check_access(spec, request.user, write=write)
    try:
        found = base_queryset(spec, request.user, write=write).filter(pk=project_id).first()
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise HttpError(404, tr("Dieses Projekt gibt es nicht."))
    return found


def _out(request, project) -> dict:
    link = ProjectBoard.objects.filter(project=project).first()
    board = None
    if link is not None:
        connection = deck.connection_for(link.connection_id)
        board = {"id": link.board_id, "title": link.board_title, "connection_id": link.connection_id,
                 "url": deck.board_url(connection, link.board_id) if connection is not None else ""}
    cards = {}
    if link is not None and connection is not None:
        rows = CardLink.objects.filter(task__project=project, task__deleted_at__isnull=True, board_id=link.board_id,
                                       gone=False).values_list("task_id", "card_id")
        cards = {str(task): deck.card_url(connection, link.board_id, card) for task, card in rows}
    return {"board": board, "cards": cards, "can_edit": bool(request.user.is_staff)}


@router.get("/projects/{project_id}")
def get_board(request, project_id: str):
    return _out(request, _project(request, project_id))


@router.get("/boards")
def list_boards(request, connection_id: str = ""):
    _admin(request)
    connection = deck.connection_for(connection_id)
    if connection is None:
        raise HttpError(400, tr("Keine Verbindung zu Nextcloud – unter Einstellungen → Verbindungen anlegen."))
    try:
        found = deck.boards(connection)
    except deck.DeckError as error:
        raise HttpError(400, str(error)) from error
    return {"connections": deck.choices(), "connection_id": str(connection.id), "boards": found}


@router.put("/projects/{project_id}")
def put_board(request, project_id: str, body: dict = Body(...)):
    _admin(request)
    project = _project(request, project_id, write=True)
    raw = body.get("board_id")
    if raw in (None, ""):
        ProjectBoard.objects.filter(project=project).delete()
        return _out(request, project)
    try:
        board_id = int(raw)
    except (TypeError, ValueError):
        raise HttpError(400, tr("Dieses Board gibt es nicht.")) from None
    connection_id = str(body.get("connection_id") or "")
    connection = deck.connection_for(connection_id)
    if connection is None:
        raise HttpError(400, tr("Diese Verbindung gibt es nicht."))
    try:
        board = next((b for b in deck.boards(connection) if b["id"] == board_id), None)
    except deck.DeckError as error:
        raise HttpError(400, str(error)) from error
    if board is None:
        raise HttpError(400, tr("Dieses Board gibt es nicht."))
    with transaction.atomic():
        ProjectBoard.objects.update_or_create(project=project, defaults={
            "connection_id": str(connection.id) if connection_id else "", "board_id": board_id,
            "board_title": board["title"], "user": request.user})
    return _out(request, project)


# --- Abgleich (0.2) -------------------------------------------------------------------------------


def _settings_out() -> dict:
    settings = SyncSettings.load()
    return {
        "enabled": settings.enabled,
        "last_sync_at": settings.last_sync_at.isoformat() if settings.last_sync_at else None,
        "last_error": settings.last_error,
        "report": settings.last_report or {},
        "waiting": Outbox.objects.count(),
        "boards": ProjectBoard.objects.count(),
    }


@router.get("/settings")
def get_settings(request):
    _admin(request)
    return _settings_out()


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    """An heisst: Aufgaben gehen nach Nextcloud - Daten nach aussen, darum frisch angemeldet."""
    _admin(request)
    require_recent_login(request)
    on = body.get("enabled")
    if not isinstance(on, bool):
        raise HttpError(400, tr("Bitte an oder aus wählen."))
    settings = SyncSettings.load()
    settings.enabled = on
    if on:
        settings.last_error, settings.last_error_at = "", None  # die Bremse loesen
    settings.save()
    return _settings_out()


@router.post("/settings/sync")
def sync_now(request):
    """Jetzt abgleichen - die Aufgabe des Zeitplans, mit ihrer Sperre."""
    _admin(request)
    if not SyncSettings.load().enabled:
        raise HttpError(409, tr("Erst den Abgleich einschalten."))
    schedule = schedules.find("projekte.deck.sync")
    if schedule is None or not schedules.run(schedule, by=request.user.get_username()):
        raise HttpError(409, tr("Ein Abgleich läuft gerade."))
    return {**_settings_out(), "run": schedules.last_run(schedule.name)}
