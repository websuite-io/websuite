"""
`/api/tickets/helpdesk` - Einstellungen und der Weg in den Helpdesk.

Nur mit Sitzung (`session_only`); eine neue oder andere Verbindung nur frisch angemeldet.

Je Unternehmen eine Konfiguration (Core 1.3.5, Stufe 6). Welche gemeint ist, sagt `company_id`
(Abfrage oder Rumpf); ohne: das gewaehlte Unternehmen der Sitzung, unter „Alle“ das erste sichtbare.
Ein Unternehmen, das das Konto nicht sieht, gibt es nicht (404).

- `GET /settings?company_id=`, `PUT /settings`: Verbindung (nur eine Frappe-Verbindung), Abstand,
  Kunde → Organisation (nur Administratoren). `GET` liefert dazu `companies`: je sichtbarem
  Unternehmen, ob es eingerichtet ist, letzter Abgleich und Fehler.
- `GET /customers?connection_id=`: die Kunden im Helpdesk, mit Vorschlag - live, fuer die Einstellungen.
- `POST /sync?company_id=`: jetzt abgleichen (wie der Zeitplan, mit Sperre) - ohne Unternehmen alle sichtbaren.
- `GET /link?ticket_id=`: wo das Team ein Ticket im Helpdesk oeffnet (im Helpdesk seines
  Unternehmens) - nur ein Ticket, das das Konto sieht; ohne Ticket die Liste im Helpdesk des
  gewaehlten Unternehmens. Portal-Konten kommen hier nicht hin.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database import companies
from core.backend.platform import connections, schedules
from core.backend.platform.portal import is_portal
from core.backend.registry.access import is_allowed
from modules.crm.public import organization_fits_company
from modules.tickets.public import team_ticket, ticket_external

from . import sync
from .helpdesk import Helpdesk, HelpdeskError
from .models import SOURCE, CustomerMapping, HelpdeskSettings, Outbox
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Anbindung an den Helpdesk richtet nur ein Administrator ein."))


def _visible(request) -> list[tuple[str, str]]:
    """Die Unternehmen, die das Konto gerade sieht - `(kennung, name)` in ihrer Reihenfolge."""
    from core.backend.platform.models import Company

    visible = companies.visible_ids(request.user)
    return [(str(pk), name) for pk, name in Company.objects.filter(pk__in=visible)
            .order_by("position", "created_at").values_list("pk", "name")]


def chosen(request, value=None) -> HelpdeskSettings:
    """
    Die Konfiguration, um die es geht: die von `company_id` (fremd: 404), sonst die des gewaehlten
    Unternehmens, unter „Alle“ die des ersten sichtbaren. Ungespeichert, wenn es noch keine gibt.
    """
    if value not in (None, ""):
        return HelpdeskSettings.of_company(companies.check_company(request.user, value))
    visible = _visible(request)
    if not visible:
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    return HelpdeskSettings.of_company(visible[0][0])


def companies_out(request) -> list[dict]:
    """Je sichtbarem Unternehmen der Stand seiner Konfiguration - fuer den Umschalter mit Punkt."""
    configs = {str(s.company_id): s for s in HelpdeskSettings.objects.all()}
    out = []
    for pk, name in _visible(request):
        found = configs.get(pk)
        out.append({
            "company_id": pk, "company_name": name, "ready": bool(found and found.ready),
            "last_sync_at": found.last_sync_at.isoformat() if found and found.last_sync_at else None,
            "last_error": found.last_error if found else "",
        })
    return out


def settings_out(settings: HelpdeskSettings, request) -> dict:
    from core.backend.platform.models import Company

    saved = settings.pk is not None
    mappings = CustomerMapping.objects.filter(settings=settings).select_related("organization") if saved else []
    return {
        "company_id": settings.company_pk(),
        "company_name": Company.objects.filter(pk=settings.company_id).values_list("name", flat=True).first() or "",
        "companies": companies_out(request),
        "connection_id": settings.connection_id, "interval_minutes": settings.interval_minutes,
        "last_sync_at": settings.last_sync_at.isoformat() if settings.last_sync_at else None,
        "last_error": settings.last_error, "last_report": settings.last_report,
        "pending": Outbox.objects.filter(settings=settings).count() if saved else 0,
        "customers": [
            {"customer": m.customer, "organization_id": str(m.organization_id) if m.organization_id else None,
             "organization_name": m.organization.name if m.organization_id else "", "present": m.present}
            for m in mappings
        ],
    }


@router.get("/settings")
def get_settings(request, company_id: str = ""):
    require_admin(request)
    return settings_out(chosen(request, company_id), request)


@router.get("/customers")
def customers(request, connection_id: str):
    require_admin(request)
    connection = connections.get(connection_id, "frappe")
    if connection is None:
        raise HttpError(404, tr("Diese Verbindung gibt es nicht."))
    try:
        names = Helpdesk.for_connection(connection).customers()
    except HelpdeskError as error:
        raise HttpError(502, str(error)) from error
    return {"customers": [{"customer": name, "suggested": sync.suggest_organization(name)} for name in names]}


@router.put("/settings")
def put_settings(request, body: dict = Body(...), company_id: str = ""):
    require_admin(request)
    settings = chosen(request, body.get("company_id") or company_id)
    if "connection_id" in body:
        connection_id = str(body.get("connection_id") or "")
        if connection_id != (settings.connection_id or ""):
            # Nur eine Frappe-Verbindung; ein Wechsel nur frisch angemeldet (der Abgleich nimmt ihren Schluessel).
            if connection_id and connections.get(connection_id, "frappe") is None:
                raise HttpError(400, tr("Diese Verbindung gibt es nicht."))
            require_recent_login(request)
            settings.last_modified = ""  # andere Instanz: alles neu holen
        settings.connection_id = connection_id
    if "interval_minutes" in body:
        value = body.get("interval_minutes")
        try:
            minutes = int(value or 2) if not isinstance(value, bool) else None
        except (TypeError, ValueError):
            minutes = None
        if minutes is None:
            raise HttpError(400, tr("{key} ist eine Zahl.", key="interval_minutes"))
        settings.interval_minutes = max(1, min(minutes, 1440))
    rows = [row for row in body.get("customers") or [] if isinstance(row, dict) and row.get("customer")]
    for row in rows:
        # Nur eine Organisation, an der Tickets dieses Unternehmens haengen duerfen (und die es gibt).
        if row.get("organization_id") and not organization_fits_company(row["organization_id"], settings.company_pk()):
            raise HttpError(400, tr("Diese Organisation passt nicht zu diesem Unternehmen."))
    settings.save()  # eine neue Konfiguration braucht ihre Kennung fuer die Kunden
    changed = False
    for row in rows:
        organization_id = row.get("organization_id") or None
        mapping = CustomerMapping.objects.filter(settings=settings, customer=str(row["customer"])[:140]).first()
        if mapping is None:
            CustomerMapping.objects.create(settings=settings, customer=str(row["customer"])[:140],
                                           organization_id=organization_id)
            changed = changed or bool(organization_id)
        elif str(mapping.organization_id or "") != str(organization_id or ""):
            CustomerMapping.objects.filter(pk=mapping.pk).update(organization_id=organization_id)
            changed = True
    if changed:
        settings.last_modified = ""  # neu zugeordnete Kunden: ihre aelteren Tickets auch holen
    settings.save()
    return settings_out(settings, request)


@router.post("/sync")
def sync_now(request, company_id: str = ""):
    """Jetzt abgleichen - mit `company_id` nur dieses Unternehmen, sonst alle sichtbaren."""
    require_admin(request)
    settings = chosen(request, company_id)
    wanted = {settings.company_pk()} if company_id else {pk for pk, _ in _visible(request)}
    if not any(s.company_pk() in wanted for s in HelpdeskSettings.ready_ones()):
        raise HttpError(409, tr("Erst eine Verbindung wählen."))
    schedule = schedules.find("tickets.helpdesk.sync")
    token = sync.only_companies.set(wanted)
    try:
        if schedule is None or not schedules.run(schedule, by=request.user.get_username()):
            raise HttpError(409, tr("Ein Abgleich läuft gerade."))
    finally:
        sync.only_companies.reset(token)
    return {**settings_out(HelpdeskSettings.of_company(settings.company_pk()), request),
            "run": schedules.last_run(schedule.name)}


@router.get("/link")
def link(request, ticket_id: str = ""):
    """
    Mit Ticket: nur eines, das dieses Konto sieht (Recht auf die Tickets, eigenes Unternehmen) - sonst
    gibt es das Ticket nicht (404); der Helpdesk ist der seines Unternehmens. Ohne Ticket: die Liste im
    Helpdesk des ersten sichtbaren Unternehmens, das einen hat.
    """
    ticket = None
    if ticket_id:
        if is_portal(request.user) or not is_allowed(request.user, "tickets") \
                or team_ticket(ticket_id, user=request.user) is None:
            raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
        ticket = ticket_external(ticket_id)
        settings = HelpdeskSettings.objects.filter(company_id=ticket["company_id"]).first()
    else:
        visible = [pk for pk, _ in _visible(request)]
        settings = next((s for s in HelpdeskSettings.ready_ones() if s.company_pk() in visible), None)
    connection = connections.get(settings.connection_id, "frappe") if settings is not None and settings.ready else None
    if connection is None:
        raise HttpError(409, tr("Der Helpdesk ist nicht eingerichtet."))
    try:
        helpdesk = Helpdesk.for_connection(connection)
    except HelpdeskError as error:
        raise HttpError(409, str(error)) from error
    name = ""
    if ticket is not None and ticket["external_source"] == SOURCE and ticket["external_id"]:
        name = settings.remote_name(ticket["external_id"])
    return {"url": helpdesk.ticket_url(name), "linked": bool(name)}
