"""
Die Endpunkte des Kunden-Portals.

**Team** (`/api/kundenportal`, nur Admins): Zugänge je Organisation. Ein Start-Passwort
erzeugt der Server und gibt es genau einmal heraus; gespeichert wird nur sein Hash.

**Kundenansicht** (`/api/kundenportal/preview`, Kunden-Portal 0.5): wer im Team die Organisation
im CRM sieht, öffnet das Portal so, wie ihr Kunde es sieht - nur lesen, nur in der Sitzung, mit
Eintrag im Ereignisspeicher. Die Vorschau selbst steht im Core (`platform/portal.py`).

**Kunden** (`/api/portal`, Portal-Konten dieses Moduls): jede Anfrage holt zuerst Organisation und
Rechte des Zugangs (`portal_scope`, `access.py`) und reicht die Organisation an `modules/tickets/public/`
weiter, das nur Tickets dieser Organisation und nur Kundensichtbares herausgibt; was der Zugang nach
seinen Projekten nicht sieht, filtert `portal_scope`. Den Projektstand bringt die Erweiterung
`kundenportal.projekte`. Eine fremde oder nicht erlaubte Ticket-id ergibt 404, nicht 403 - es soll
nicht einmal erkennbar sein, dass es sie gibt. Zugänge verwalten im Portal: `accounts.py`.

**Unternehmen** (Core 1.3.5, Stufe 4): jeder Zugang gehört einem Unternehmen - Anliegen, Projekte,
Leistungen und Rechnungen kommen nur aus diesem (`scope.company_id`). Das Team sieht und verwaltet nur
Zugänge und Einladungen der Unternehmen, die es gerade sieht (`visible_ids`); neue legt es im gewählten
an (unter „Alle“ im genannten, `company_id`).
"""

import secrets

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import Body, File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile

from core.backend.platform.uploads import upload_limit
from ninja.security import django_auth

from core.backend.accounts.password_reset import send_login_link
from core.backend.accounts.reauth import require_recent_login
from core.backend.database.companies import creation_company, visible_ids
from core.backend.database.actor import acting_as
from core.backend.platform.event_log import record
from core.backend.platform.models import PortalAccount
from core.backend.platform.portal import (
    end_preview,
    issue_login_link,
    login_link_url,
    preview_subject,
    revoke_login_links,
    start_preview,
)
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled
from modules.crm.public import organization_addressee, organization_fits_company, organization_summary
from modules.tickets.public import (
    ATTACHMENT_REQUEST_BYTES,
    AttachmentError,
    TicketNotFound,
    add_customer_attachments,
    add_customer_reply,
    serve_customer_attachment,
    cancel_customer_ticket,
    create_customer_ticket,
    resolve_customer_ticket,
    customer_ticket,
    customer_tickets,
)

from . import accounts, invitations, state
from .access import (DEFAULT, RightsError, limit_downloads, limit_upload_bytes, limit_writes, parse_rights,
                     portal_scope, preview_company, project_choices)
from .events import customer_ticket_created, customer_ticket_parent
from .models import Invitation
from .seen import mark_seen, with_unread
from core.backend.i18n import tr

MODULE = "kundenportal"
User = get_user_model()

#: Was das Team in der Kundenansicht braucht, um dasselbe zu sehen (`require_subject`): die
#: Organisation (CRM) und für Anliegen und Anhänge die Tickets.
SEES_ORGANIZATION = ("crm",)
SEES_TICKETS = ("crm", "tickets")

# --- Team ---------------------------------------------------------------------

team_router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Portal-Zugänge verwaltet nur ein Administrator."))


def new_password() -> str:
    """Lesbar genug zum Durchgeben, lang genug gegen Raten."""
    return secrets.token_urlsafe(12)


def account_out(account: PortalAccount) -> dict:
    return accounts.account_out(account, team=True)


def find_account(request, user_id: int) -> PortalAccount:
    """Ein Zugang eines Unternehmens, das das Konto gerade sieht - sonst 404 (Stufe 4)."""
    account = (PortalAccount.objects.select_related("user", "company")
               .filter(user_id=user_id, module=MODULE, company_id__in=visible_ids(request.user)).first())
    if account is None:
        raise HttpError(404, tr("Diesen Zugang gibt es nicht."))
    return account


def team_company(request, wanted=None):
    """
    Das Unternehmen, in dem das Team einen Zugang oder eine Einladung anlegt (Stufe 4): das gewählte,
    unter „Alle“ das genannte (`company_id`) oder das Haupt-Unternehmen - fremde gibt es nicht (404).
    """
    return creation_company(request.user, wanted or None)


@team_router.get("/accounts")
def list_accounts(request, organization_id: str, company_id: str = ""):
    """
    Die Zugänge der Organisation in den Unternehmen, die das Konto sieht; Projekte zur Wahl aus dem
    Unternehmen, in dem es anlegt (`company_id` unter „Alle“).
    """
    require_admin(request)
    company = team_company(request, company_id)
    visible = visible_ids(request.user)
    return {"accounts": [account_out(a) for a in accounts.accounts_of(organization_id, visible)], "mail_ready": mail_ready(),
            # Die Projekte, die man einem Zugang geben kann (Kunden-Portal 0.5) - leer ohne `kundenportal.projekte`.
            "projects": [{key: p[key] for key in ("id", "number", "name", "support")}
                         for p in project_choices(organization_id, company.pk)],
            # Einladungslinks (Stufe 2): die offenen, und wen ein neuer vorschlägt (Ansprechpartner, sonst
            # die Mail der Organisation).
            "invitations": [invitations.invitation_out(i) for i in
                            state.open_invitations(organization_id).filter(company_id__in=visible)
                            .select_related("created_by")],
            "invitee": organization_addressee(organization_id),
            # In welchem Unternehmen neue Zugänge und Einladungen entstehen (Stufe 4).
            "company_id": str(company.pk),
            "portal_state": state.state_of(organization_id)}


# --- Einladungslinks (Stufe 2) ---------------------------------------------------


@team_router.post("/invitations")
def create_invitation(request, body: dict = Body(...)):
    """
    Ein Einladungslink für eine Organisation - für jede, nicht nur Kunden. Der Link kommt nur jetzt im
    Klartext (zum Kopieren); mit `send` geht er zusätzlich an `email`. Frisch angemeldet: ein Geheimnis entsteht.
    """
    require_admin(request)
    require_recent_login(request)
    organization_id = str(body.get("organization_id") or "")
    organization = organization_summary(organization_id)
    if organization is None:
        raise HttpError(400, tr("Diese Organisation gibt es nicht."))
    company = team_company(request, body.get("company_id"))
    accounts.check_fits(organization["id"], company)
    rights = None
    if any(key in body for key in accounts.RIGHT_KEYS):
        try:
            rights = parse_rights(body, organization_id, DEFAULT, company.pk)
        except RightsError as error:
            raise HttpError(400, str(error)) from error
    invitation, secret = invitations.create(
        organization_id=organization["id"], company=company, email=str(body.get("email") or ""),
        first_name=str(body.get("first_name") or ""), last_name=str(body.get("last_name") or ""),
        contact_id=str(body.get("contact_id") or ""), rights=rights, created_by=request.user,
    )
    link = invitations.register_url(secret, request, company=company)
    sent = False
    if body.get("send") is True:
        if not invitation.email:
            raise HttpError(400, tr("Für die Mail fehlt die E-Mail-Adresse."))
        sent = invitations.send(invitation, link, organization["name"])
    record("kundenportal.invitation.created", source=MODULE, subject_type="crm.organization",
           subject_id=organization["id"], actor=request.user,
           properties={"invitation": str(invitation.id), "sent": sent},
           company=str(invitation.company_id))
    return {"invitation": invitations.invitation_out(invitation), "link": link, "sent": sent}


@team_router.delete("/invitations/{invitation_id}")
def revoke_invitation(request, invitation_id: str):
    """Einen Einladungslink widerrufen - er gilt sofort nicht mehr. Nimmt nur weg: ohne frische Anmeldung."""
    require_admin(request)
    try:
        invitation = Invitation.objects.filter(pk=invitation_id, company_id__in=visible_ids(request.user)).first()
    except (ValueError, ValidationError):
        invitation = None
    if invitation is None:
        raise HttpError(404, tr("Diese Einladung gibt es nicht."))
    invitations.revoke(invitation)
    record("kundenportal.invitation.revoked", source=MODULE, subject_type="crm.organization",
           subject_id=invitation.organization_id, actor=request.user, properties={"invitation": str(invitation.id)},
           company=str(invitation.company_id))
    return {"ok": True}


def mail_ready() -> bool:
    return accounts.mail_ready()


@team_router.post("/accounts")
def create_account(request, body: dict = Body(...)):
    require_admin(request)
    # Ein Geheimnis entsteht (Link, Passwort): frische Anmeldung (Sicherheits-Review 25.10.2026).
    require_recent_login(request)
    organization_id = str(body.get("organization_id") or "")
    if organization_summary(organization_id) is None:
        raise HttpError(400, tr("Diese Organisation gibt es nicht."))
    company = team_company(request, body.get("company_id"))
    # Rechte (Kunden-Portal 0.5): ohne Angabe die Vorgabe; der erste Zugang einer Organisation ist ihr Admin.
    try:
        rights = parse_rights(body, organization_id, DEFAULT, company.pk)
    except RightsError as error:
        raise HttpError(400, str(error)) from error
    # Ohne Passwort (gewünscht am 25.10.2026): der Kunde meldet sich über den Anmeldelink an und
    # legt sein Passwort selbst fest - niemand sonst kennt es.
    account = accounts.create_access(
        organization_id=organization_id, company=company, username=str(body.get("username") or ""),
        email=str(body.get("email") or ""),
        first_name=str(body.get("first_name") or ""), last_name=str(body.get("last_name") or ""),
        rights=rights, created_by=request.user,
    )
    secret = issue_login_link(account.user, created_by=request.user)
    return {"account": account_out(account), "link": login_link_url(secret, request, company=account.company)}


@team_router.post("/accounts/{user_id}/link")
def new_link(request, user_id: int):
    """Ein neuer Anmeldelink - der alte gilt danach nicht mehr. Nur jetzt im Klartext zu sehen."""
    require_admin(request)
    # Ein Geheimnis entsteht (Link, Passwort): frische Anmeldung (Sicherheits-Review 25.10.2026).
    require_recent_login(request)
    account = find_account(request, user_id)
    secret = issue_login_link(account.user, created_by=request.user)
    return {"account": account_out(account), "link": login_link_url(secret, request, company=account.company)}


@team_router.delete("/accounts/{user_id}/link")
def revoke_link(request, user_id: int):
    """Den Anmeldelink sperren - etwa, wenn er in falsche Hände geraten ist."""
    require_admin(request)
    account = find_account(request, user_id)
    revoke_login_links(account.user)
    return {"account": account_out(account)}


@team_router.post("/accounts/{user_id}/invite")
def invite(request, user_id: int):
    """Die Einladung (noch einmal) schicken: ein neuer Anmeldelink per Mail - der alte gilt danach nicht mehr."""
    require_admin(request)
    # Ein Geheimnis entsteht (Link, Passwort): frische Anmeldung (Sicherheits-Review 25.10.2026).
    require_recent_login(request)
    account = find_account(request, user_id)
    if not account.user.email:
        raise HttpError(400, tr("Dieser Zugang hat keine E-Mail-Adresse."))
    secret = issue_login_link(account.user, created_by=request.user)
    if not send_login_link(account.user, login_link_url(secret, request, company=account.company)):
        raise HttpError(400, tr("Die Einladung ging nicht hinaus - ist ein SMTP-Server eingestellt?"))
    return {"ok": True, "account": account_out(account)}


@team_router.post("/accounts/{user_id}/password")
def reset_password(request, user_id: int):
    require_admin(request)
    # Ein Geheimnis entsteht (Link, Passwort): frische Anmeldung (Sicherheits-Review 25.10.2026).
    require_recent_login(request)
    account = find_account(request, user_id)
    password = new_password()
    account.user.set_password(password)
    account.user.save(update_fields=["password"])
    return {"account": account_out(account), "password": password}


@team_router.delete("/accounts/{user_id}/two-factor")
def reset_two_factor(request, user_id: int):
    """
    Den zweiten Faktor eines Zugangs zurücksetzen (Gerät verloren, keine Codes mehr) - nur Admins,
    frisch angemeldet; die Sitzungen des Zugangs enden. Verlangt das Unternehmen ihn, richtet der Kunde
    ihn bei der nächsten Anmeldung neu ein.
    """
    from core.backend.accounts.two_factor_api import reset_by_team

    require_admin(request)
    require_recent_login(request)
    account = find_account(request, user_id)
    reset_by_team(account.user, actor=request.user, company=str(account.company_id))
    return {"account": account_out(account)}


@team_router.put("/accounts/{user_id}")
def update_account(request, user_id: int, body: dict = Body(...)):
    """Sperren/entsperren und Rechte (Kunden-Portal 0.5, frisch angemeldet) - der letzte Portal-Admin bleibt."""
    require_admin(request)
    account = find_account(request, user_id)
    accounts.change(account, body, team=True, request=request)
    return {"account": account_out(account)}


@team_router.delete("/accounts/{user_id}")
def delete_account(request, user_id: int):
    """Das Konto geht, seine Tickets und Antworten bleiben (ohne Namen). Der letzte Portal-Admin bleibt, außer er ist der einzige Zugang."""
    require_admin(request)
    accounts.remove(find_account(request, user_id), team=True)
    return {"ok": True}


# --- Kundenansicht (Team) -----------------------------------------------------


@team_router.post("/preview")
def open_preview(request, body: dict = Body(...)):
    """
    Die Kundenansicht einer Organisation öffnen - für jedes Konto des Teams, das das CRM sieht
    (die Organisationen sind dort gemeinsam). Nur mit Sitzung: der Router ist `session_only`, und
    `start_preview` prüft es noch einmal. Was die Vorschau zeigt, prüft jeder Endpunkt des Portals
    gegen die Rechte des Teams (`require_subject(..., preview_modules=…)`).
    """
    organization_id = str(body.get("organization_id") or "")
    if not is_enabled("crm") or not is_allowed(request.user, "crm"):
        raise HttpError(403, tr("Die Kundenansicht öffnet nur, wer die Organisation im CRM sieht."))
    organization = organization_summary(organization_id)
    # Nur eine Organisation des Unternehmens, in dem das Konto arbeitet (bei getrennter Kundenkartei).
    if organization is None or not organization_fits_company(organization["id"], preview_company(request)):
        raise HttpError(400, tr("Diese Organisation gibt es nicht."))
    start_preview(request, MODULE, organization["id"])
    record("kundenportal.preview.opened", source=MODULE, subject_type="crm.organization",
           subject_id=organization["id"], actor=request.user, properties={"organization": organization["name"]},
           company=preview_company(request))
    return {"ok": True, "organization": {"id": organization["id"], "name": organization["name"]}}


@team_router.delete("/preview")
def close_preview(request):
    """Die Kundenansicht beenden - danach liefert das Portal diesem Konto nichts mehr."""
    organization_id = preview_subject(request, MODULE)
    if end_preview(request, MODULE) and organization_id:
        record("kundenportal.preview.closed", source=MODULE, subject_type="crm.organization",
               subject_id=organization_id, actor=request.user)
    return {"ok": True}


# --- Kunden -------------------------------------------------------------------
#
# Jeder Endpunkt beginnt mit `portal_scope` (Kunden-Portal 0.5): Organisation und Rechte des Zugangs.
# Was der Zugang nicht sehen darf, gibt es für ihn nicht (404).

portal_router = Router(auth=django_auth)


@portal_router.get("/me")
def me(request):
    scope = portal_scope(request, preview_modules=SEES_ORGANIZATION)
    organization = organization_summary(scope.organization_id)
    # In der Kundenansicht weiss das Team, welche Organisation es ansieht - der Kunde bekommt die Kennung nicht.
    preview = scope.preview
    return {
        "organization": ({"name": organization["name"], **({"id": organization["id"]} if preview else {})}
                         if organization else None),
        "user": {"first_name": request.user.first_name, "last_name": request.user.last_name,
                 "username": request.user.get_username()},
        "preview": preview,
        # Was dieser Zugang darf - die Oberfläche blendet danach aus; geprüft wird an jedem Endpunkt.
        "access": {**scope.rights.out(), "read_only": scope.read_only,
                   "manage_accounts": not preview and scope.rights.may_manage},
    }


@portal_router.get("/tickets")
def tickets(request, q: str = "", state: str = "", project: str = ""):
    """
    Die Anliegen der Organisation, die dieser Zugang sieht - `unread`, wenn das Team seit dem letzten
    Öffnen etwas getan hat. `q` sucht in Betreff, Text, Nummer und öffentlichem Verlauf (Kunden-Portal
    1.0), `state` ist `open` oder `done`, `project` ein Projekt, das der Zugang sieht (0.6); gefiltert
    wird am Server, nach denselben Rechten. `projects`: die Projekte zur Wahl (leer ohne `kundenportal.projekte`).
    """
    scope = portal_scope(request, preview_modules=SEES_TICKETS)
    state = state if state in ("open", "done") else ""
    found = scope.visible_tickets(customer_tickets(scope.organization_id, scope.company_id, query=q[:100], state=state))
    choices = [{"id": str(c["id"]), "number": c.get("number") or "", "name": c.get("name") or ""}
               for c in scope.choices() if scope.allows_project(c["id"])]
    project = str(project or "")[:64]
    if project:
        # Ein fremdes oder nicht erlaubtes Projekt findet nichts - wie eines, das es nicht gibt.
        mapping = scope.ticket_projects(t["id"] for t in found) if any(c["id"] == project for c in choices) else {}
        found = [t for t in found if mapping.get(t["id"]) == project]
    if scope.preview:
        # Gelesen ist je Zugang des Kunden - das Team sieht keinen davon, also nichts als neu.
        found = [{**t, "unread": False} for t in found]
    else:
        found = with_unread(found, request.user)
    return {"tickets": found, "unread": sum(1 for t in found if t["unread"]), "projects": choices}


def _project_for_new_ticket(scope, body: dict) -> dict:
    """
    Wohin ein neues Anliegen kommt, wenn der Zugang nur ausgewählte Projekte sieht: ein gewähltes
    Projekt muss erlaubt sein; ohne Wahl „Support“, wenn erlaubt, sonst das erste erlaubte Projekt.
    """
    if scope.all_projects:
        return body
    chosen = str(body.get("project_id") or "")
    if chosen:
        if not scope.allows_project(chosen):
            raise HttpError(400, tr("Dieses Projekt gibt es nicht."))
        return body
    choices = [c for c in scope.choices() if scope.allows_project(c["id"])]
    if any(c.get("support") for c in choices):
        return body  # ohne Wahl kommt es nach „Support“ (`projekte.tickets`)
    others = [c for c in choices if not c.get("support")]
    if not others:
        raise HttpError(400, tr("Für Ihren Zugang ist kein Projekt freigegeben, in dem Sie ein Anliegen anlegen können."))
    return {**body, "project_id": str(others[0]["id"])}


@portal_router.post("/tickets")
def create_ticket(request, body: dict = Body(...)):
    scope = portal_scope(request, preview_modules=SEES_TICKETS)
    scope.require_write()
    limit_writes(request)
    organization_id = scope.organization_id
    if organization_summary(organization_id) is None:
        raise HttpError(400, tr("Ihr Zugang gehört zu keiner Organisation mehr."))
    body = _project_for_new_ticket(scope, body)
    try:
        with transaction.atomic(), acting_as(request.user):
            # Woran das Anliegen hängt, steht vorn in seiner Nummer - das Projekt weiß eine Erweiterung.
            answers = customer_ticket_parent.send(sender=None, organization_id=organization_id, data=body,
                                                  company_id=scope.company_id)
            parent = next((str(answer) for _, answer in answers if answer), "")
            ticket = create_customer_ticket(organization_id, request.user, str(body.get("title") or ""),
                                            str(body.get("description") or ""), parent=parent,
                                            company_id=scope.company_id)
            # Erweiterungen haengen ihr Teil an, etwa das gewaehlte Projekt - in derselben Transaktion.
            customer_ticket_created.send(sender=None, organization_id=organization_id, ticket_id=ticket["id"], data=body,
                                         company_id=scope.company_id)
            return ticket
    except ValueError as error:
        raise HttpError(400, str(error)) from error


def _ticket_scope(request, ticket_id: str, *, write: bool = False):
    """Organisation und Rechte - und das Anliegen muss für diesen Zugang sichtbar sein (sonst 404)."""
    scope = portal_scope(request, preview_modules=SEES_TICKETS)
    if write:
        scope.require_write()
    scope.require_ticket(ticket_id)
    return scope


@portal_router.get("/tickets/{ticket_id}")
def ticket(request, ticket_id: str):
    """Ein Anliegen mit Verlauf - Öffnen heißt gelesen, nur nicht in der Kundenansicht des Teams."""
    scope = _ticket_scope(request, ticket_id)
    try:
        found = customer_ticket(scope.organization_id, ticket_id, scope.company_id)
    except TicketNotFound as error:
        raise HttpError(404, str(error)) from error
    if not scope.preview:
        mark_seen(request.user, found["id"])
    return found


@portal_router.post("/tickets/{ticket_id}/replies")
def reply(request, ticket_id: str, body: dict = Body(...)):
    scope = _ticket_scope(request, ticket_id, write=True)
    limit_writes(request)
    try:
        with acting_as(request.user):
            return add_customer_reply(scope.organization_id, ticket_id, request.user, str(body.get("body") or ""),
                                      company_id=scope.company_id)
    except TicketNotFound as error:
        raise HttpError(404, str(error)) from error
    except ValueError as error:
        raise HttpError(400, str(error)) from error


@portal_router.post("/tickets/{ticket_id}/resolve")
def resolve(request, ticket_id: str):
    """„Erledigt“: der Kunde braucht nichts mehr."""
    scope = _ticket_scope(request, ticket_id, write=True)
    try:
        return resolve_customer_ticket(scope.organization_id, ticket_id, request.user, company_id=scope.company_id)
    except TicketNotFound as error:
        raise HttpError(404, tr("Dieses Anliegen gibt es nicht.")) from error


@portal_router.post("/tickets/{ticket_id}/cancel")
def cancel(request, ticket_id: str):
    """„Stornieren“: der Kunde zieht das Anliegen zurueck."""
    scope = _ticket_scope(request, ticket_id, write=True)
    try:
        return cancel_customer_ticket(scope.organization_id, ticket_id, request.user, company_id=scope.company_id)
    except TicketNotFound as error:
        raise HttpError(404, tr("Dieses Anliegen gibt es nicht.")) from error
    except ValueError as error:
        raise HttpError(400, str(error)) from error


@portal_router.post("/tickets/{ticket_id}/attachments")
@upload_limit(ATTACHMENT_REQUEST_BYTES)
def upload_attachments(request, ticket_id: str, files: list[UploadedFile] = File(...), event_id: str = Form("")):
    """Dateien an das eigene Anliegen - an die eigene Antwort (`event_id`) oder ans Anlegen (Kunden-Portal 0.4)."""
    scope = _ticket_scope(request, ticket_id, write=True)
    limit_writes(request)
    limit_upload_bytes(request, files)
    try:
        return add_customer_attachments(scope.organization_id, ticket_id, request.user, files, event_id or None,
                                        company_id=scope.company_id)
    except TicketNotFound as error:
        raise HttpError(404, str(error)) from error
    except AttachmentError as error:
        raise HttpError(400, str(error)) from error


@portal_router.get("/attachments/{attachment_id}")
def download_attachment(request, attachment_id: str, download: bool = False):
    scope = portal_scope(request, preview_modules=SEES_TICKETS)
    limit_downloads(request)
    try:
        return serve_customer_attachment(scope.organization_id, attachment_id, download=download,
                                         allow=scope.allows_ticket, company_id=scope.company_id)
    except TicketNotFound as error:
        raise HttpError(404, tr("Diesen Anhang gibt es nicht.")) from error


@portal_router.post("/export")
def export_own_data(request):
    """Eigene Daten als ZIP (Kunden-Portal 1.0, DSGVO) - frisch angemeldet, gebremst, protokolliert (`export.py`)."""
    from .export import export_response

    return export_response(request, portal_scope(request, preview_modules=SEES_TICKETS))
