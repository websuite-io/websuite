"""
`/api/tickets/deck` - die Einstellungen der Erweiterung, nur fuer Administratoren.

Je Unternehmen eine Konfiguration (Core 1.3.5, Stufe 6). Welche gemeint ist, sagt `company_id`
(Abfrage oder Rumpf); ohne: das gewaehlte Unternehmen der Sitzung, unter „Alle“ das erste sichtbare.
Ein Unternehmen, das das Konto nicht sieht, gibt es nicht (404).

- `GET /settings?company_id=`: Stand, Zuordnungen, Status - und `companies`: je sichtbarem
  Unternehmen, ob es eingerichtet ist, letzter Abgleich und Fehler (fuer den Umschalter).
- `GET /board?connection_id=&board_id=&company_id=`: Boards der Verbindung; mit Board dessen Spalten
  (mit Vorschlag fuer den Status) und Labels - live aus Deck, fuer die Einstellungsseite.
- `PUT /settings`: Verbindung (nur eine Nextcloud), Board, Spalte → Status, Eingangsspalte, Abstand,
  Label → Organisation, Unterordner fuer Anhaenge im Ordner des Kunden. Legt die Konfiguration des
  Unternehmens an, wenn es noch keine hat.
- `POST /sync?company_id=`: jetzt abgleichen (wie der Zeitplan, mit Sperre) - ohne Unternehmen alle
  sichtbaren.

Nur mit Sitzung (`session_only`); eine neue oder andere Verbindung nur frisch angemeldet.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database import companies
from core.backend.platform import connections, schedules

from . import sync
from .deck import Deck, DeckError
from .models import DeckSettings, LabelMapping, Outbox
from modules.crm.public import organization_fits_company
from .webdav import clean_folder
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Anbindung an Deck richtet nur ein Administrator ein."))


def _visible(request) -> list[tuple[str, str]]:
    """Die Unternehmen, die das Konto gerade sieht - `(kennung, name)` in ihrer Reihenfolge."""
    from core.backend.platform.models import Company

    visible = companies.visible_ids(request.user)
    return [(str(pk), name) for pk, name in Company.objects.filter(pk__in=visible)
            .order_by("position", "created_at").values_list("pk", "name")]


def chosen(request, value=None) -> DeckSettings:
    """
    Die Konfiguration, um die es geht: die von `company_id` (fremd: 404), sonst die des gewaehlten
    Unternehmens, unter „Alle“ die des ersten sichtbaren. Ungespeichert, wenn es noch keine gibt.
    """
    if value not in (None, ""):
        return DeckSettings.of_company(companies.check_company(request.user, value))
    visible = _visible(request)
    if not visible:
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    return DeckSettings.of_company(visible[0][0])


def companies_out(request) -> list[dict]:
    """Je sichtbarem Unternehmen der Stand seiner Konfiguration - fuer den Umschalter mit Punkt."""
    configs = {str(s.company_id): s for s in DeckSettings.objects.all()}
    out = []
    for pk, name in _visible(request):
        found = configs.get(pk)
        out.append({
            "company_id": pk, "company_name": name, "ready": bool(found and found.ready),
            "last_sync_at": found.last_sync_at.isoformat() if found and found.last_sync_at else None,
            "last_error": found.last_error if found else "",
        })
    return out


def settings_out(settings: DeckSettings, request) -> dict:
    from core.backend.platform.models import Company

    saved = settings.pk is not None
    outbox = Outbox.objects.filter(settings=settings) if saved else Outbox.objects.none()
    labels = LabelMapping.objects.filter(settings=settings).select_related("organization") if saved else []
    return {
        "company_id": settings.company_pk(),
        "company_name": Company.objects.filter(pk=settings.company_id).values_list("name", flat=True).first() or "",
        "companies": companies_out(request),
        "connection_id": settings.connection_id, "board_id": settings.board_id, "board_title": settings.board_title,
        "stack_status": settings.stack_status, "inbox_stack_id": settings.inbox_stack_id,
        "interval_minutes": settings.interval_minutes,
        "ticket_label_id": settings.ticket_label_id, "cancelled_label_id": settings.cancelled_label_id,
        "label_field": settings.label_field, "attachment_folder": settings.attachment_folder,
        "last_sync_at": settings.last_sync_at.isoformat() if settings.last_sync_at else None,
        "last_error": settings.last_error, "last_report": settings.last_report,
        "pending": outbox.count(),
        "pending_attachments": outbox.filter(kind=Outbox.ATTACHMENT).count(),
        "labels": [
            {"label_id": m.label_id, "title": m.label_title, "organization_id": str(m.organization_id) if m.organization_id else None,
             "organization_name": m.organization.name if m.organization_id else "", "present": m.present}
            for m in labels
        ],
        "statuses": list(sync.STATUSES),
    }


@router.get("/settings")
def get_settings(request, company_id: str = ""):
    require_admin(request)
    return settings_out(chosen(request, company_id), request)


@router.get("/board")
def board(request, connection_id: str, board_id: int | None = None, company_id: str = ""):
    require_admin(request)
    connection = connections.get(connection_id, "nextcloud")
    if connection is None:
        raise HttpError(404, tr("Diese Verbindung gibt es nicht."))
    try:
        deck = Deck.for_connection(connection)
        out = {"boards": deck.boards(), "stacks": [], "labels": []}
        if board_id:
            out["stacks"] = [{"id": s["id"], "title": s["title"], "cards": len(s["cards"]), "suggested": sync.suggest_status(s["title"])}
                             for s in deck.stacks(board_id)]
            settings = chosen(request, company_id)
            out["labels"] = [{**label, "suggested": sync.suggest_organization(settings, label["title"])}
                             for label in deck.labels(board_id)]
    except DeckError as error:
        raise HttpError(502, str(error)) from error
    return out


def _number(value, key: str) -> int | None:
    """Eine Kennung oder Zahl aus dem Rumpf - leer ist `None`, Unsinn 400 (nicht 500)."""
    if value in (None, "", 0):
        return None
    if isinstance(value, bool):
        raise HttpError(400, tr("{key} ist eine Zahl.", key=key))
    try:
        return int(value)
    except (TypeError, ValueError):
        raise HttpError(400, tr("{key} ist eine Zahl.", key=key)) from None


def choose_connection(request, settings, value) -> None:
    """Nur eine Nextcloud-Verbindung; ein Wechsel nur frisch angemeldet (der Abgleich nimmt ihren Zugang)."""
    connection_id = str(value or "")
    if connection_id == (settings.connection_id or ""):
        return
    if connection_id and connections.get(connection_id, "nextcloud") is None:
        raise HttpError(400, tr("Diese Verbindung gibt es nicht."))
    require_recent_login(request)
    settings.connection_id = connection_id


@router.put("/settings")
def put_settings(request, body: dict = Body(...), company_id: str = ""):
    require_admin(request)
    settings = chosen(request, body.get("company_id") or company_id)
    if "connection_id" in body:
        choose_connection(request, settings, body.get("connection_id"))
    if "board_id" in body:
        settings.board_id = _number(body.get("board_id"), "board_id")
        settings.board_title = str(body.get("board_title") or "")[:200]
    if "stack_status" in body:
        mapping = body.get("stack_status") or {}
        if not isinstance(mapping, dict) or any(v not in sync.STATUSES for v in mapping.values()):
            raise HttpError(400, tr("Jede Spalte braucht einen Status: {statuses}", statuses=", ".join(sync.STATUSES)))
        settings.stack_status = {str(k): v for k, v in mapping.items()}
    if "inbox_stack_id" in body:
        settings.inbox_stack_id = _number(body.get("inbox_stack_id"), "inbox_stack_id")
    for key in ("ticket_label_id", "cancelled_label_id"):
        if key in body:
            setattr(settings, key, _number(body.get(key), key))
    if "label_field" in body:
        settings.label_field = str(body.get("label_field") or "").strip()[:100]
    if "interval_minutes" in body:
        settings.interval_minutes = max(1, min(_number(body.get("interval_minutes"), "interval_minutes") or 5, 1440))
    if "attachment_folder" in body:
        try:
            settings.attachment_folder = clean_folder(str(body.get("attachment_folder") or ""))
        except ValueError as error:
            raise HttpError(400, str(error)) from error
    labels = [label for label in body.get("labels") or [] if isinstance(label, dict) and label.get("label_id") is not None]
    ids = [_number(label.get("label_id"), "label_id") for label in labels]
    for label in labels:
        # Nur eine Organisation, an der Tickets dieses Unternehmens haengen duerfen (und die es gibt).
        if label.get("organization_id") and not organization_fits_company(label["organization_id"], settings.company_pk()):
            raise HttpError(400, tr("Diese Organisation passt nicht zu diesem Unternehmen."))
    settings.save()
    for label, label_id in zip(labels, ids):
        if label_id is None:
            continue
        LabelMapping.objects.update_or_create(
            settings=settings, label_id=label_id,
            defaults={"label_title": str(label.get("title") or "")[:100], "organization_id": label.get("organization_id") or None},
        )
    return settings_out(settings, request)


@router.post("/sync")
def sync_now(request, company_id: str = ""):
    """Jetzt abgleichen - mit `company_id` nur dieses Unternehmen, sonst alle sichtbaren."""
    require_admin(request)
    settings = chosen(request, company_id)
    wanted = {settings.company_pk()} if company_id else {pk for pk, _ in _visible(request)}
    if not any(s.company_pk() in wanted for s in DeckSettings.ready_ones()):
        raise HttpError(409, tr("Erst Verbindung und Board wählen."))
    schedule = schedules.find("tickets.nextcloud_deck.sync")
    token = sync.only_companies.set(wanted)
    try:
        if schedule is None or not schedules.run(schedule, by=request.user.get_username()):
            raise HttpError(409, tr("Ein Abgleich läuft gerade."))
    finally:
        sync.only_companies.reset(token)
    return {**settings_out(DeckSettings.of_company(settings.company_pk()), request), "run": schedules.last_run(schedule.name)}
