"""
`/api/crm/frappe` - Einstellungen und der Weg nach Frappe CRM.

- `GET /settings`, `PUT /settings`: Verbindung, Abstand (nur Administratoren).
- `POST /sync`: jetzt abgleichen (wie der Zeitplan, mit Sperre).
- `GET /link?kind=&record_id=`: wo man eine Organisation oder ihren Deal (`kind=deal`, die Kennung der
  Organisation) in Frappe CRM oeffnet - ohne Satz die Liste. Fuer jedes Konto des Teams.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.platform import connections, schedules

from .frappecrm import FrappeCrm, FrappeCrmError
from .models import FrappeCrmSettings, Outbox, RecordRef
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Anbindung an Frappe CRM richtet nur ein Administrator ein."))


def settings_out(settings: FrappeCrmSettings) -> dict:
    return {
        "connection_id": settings.connection_id, "interval_minutes": settings.interval_minutes,
        "last_sync_at": settings.last_sync_at.isoformat() if settings.last_sync_at else None,
        "last_error": settings.last_error, "last_report": settings.last_report,
        "pending": Outbox.objects.filter(last_error="").count(),
        #: Abgelehnt, wartet auf einen neuen Versuch oder eine Aenderung.
        "failing": Outbox.objects.exclude(last_error="").count(),
        "mirrored": {kind: RecordRef.objects.filter(kind=kind).count()
                     for kind in ("organization", "contact", "deal", "activity")},
    }


@router.get("/settings")
def get_settings(request):
    require_admin(request)
    return settings_out(FrappeCrmSettings.load())


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    settings = FrappeCrmSettings.load()
    if "connection_id" in body:
        connection_id = str(body.get("connection_id") or "")
        if connection_id != settings.connection_id:
            # Eine andere Instanz: alles neu schicken, die alten Namen gelten dort nicht.
            settings.pushed_until, settings.deals_modified = {}, ""
            RecordRef.objects.all().delete()
            Outbox.objects.all().delete()
        settings.connection_id = connection_id
    if "interval_minutes" in body:
        settings.interval_minutes = max(1, min(int(body.get("interval_minutes") or 5), 1440))
    settings.save()
    return settings_out(settings)


@router.post("/sync")
def sync_now(request):
    require_admin(request)
    if not FrappeCrmSettings.load().ready:
        raise HttpError(409, tr("Erst eine Verbindung wählen."))
    schedule = schedules.find("crm.frappe_crm.sync")
    if schedule is None or not schedules.run(schedule, by=request.user.get_username()):
        raise HttpError(409, tr("Ein Abgleich läuft gerade."))
    return {**settings_out(FrappeCrmSettings.load()), "run": schedules.last_run(schedule.name)}


@router.get("/link")
def link(request, kind: str = "organization", record_id: str = ""):
    if kind not in ("organization", "contact", "deal", "activity"):
        raise HttpError(400, tr("Unbekannte Art."))
    settings = FrappeCrmSettings.load()
    connection = connections.get(settings.connection_id, "frappe") if settings.ready else None
    if connection is None:
        raise HttpError(409, tr("Frappe CRM ist nicht eingerichtet."))
    try:
        crm = FrappeCrm.for_connection(connection)
    except FrappeCrmError as error:
        raise HttpError(409, str(error)) from error
    ref = RecordRef.objects.filter(kind=kind, record_id=record_id).first() if record_id else None
    if record_id and ref is None:
        return {"url": "", "linked": False}
    return {"url": crm.url(kind, ref.remote_name if ref else ""), "linked": ref is not None}
