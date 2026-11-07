"""
Zugänge verwalten (Kunden-Portal 0.5) - für das Team im CRM und für Portal-Admins im Portal.

Beide Wege nutzen dieselben Funktionen hier (anlegen, Rechte ändern, sperren, löschen), damit die
Regeln - erster Zugang ist Admin, letzter Admin bleibt, Kontakt im CRM - für beide gleich gelten.

**Im Portal** (`/api/portal/accounts`, `accounts_router`): nur für Zugänge mit „Zugänge verwalten“
(der Portal-Admin immer), nur die eigene Organisation, nur mit Sitzung (`session_only`; Schlüssel
gelten für Portal-Konten ohnehin nicht), nie in der Kundenansicht. Wer nicht Admin ist, verwaltet nur
Zugänge, die nicht mehr dürfen als er, und vergibt nie mehr, als er selbst hat (`check_grant`).

Heikel nach `docs/konzept/sicherheit.md`: ein neuer Zugang öffnet die Daten der Organisation einem
weiteren Menschen, und mehr Rechte ebenso - an einem offenen Browser des Portal-Admins wäre das der
Weg, sich dauerhaft einzurichten. Darum verlangen **Anlegen**, **Rechte ändern** und **Entsperren**
eine frische Anmeldung (`require_recent_login`); Sperren und Löschen nehmen nur weg und brauchen sie
nicht. Eine Sperre durch das Team (`locked_by_team`) hebt nur das Team auf. Anlegen hat eine Bremse
(`CREATE_LIMIT` je Stunde und Organisation, gezählt über die Zeit mit `throttle.too_often` - Löschen
setzt sie nicht zurück). Der Anmeldelink des neuen Zugangs geht nur per Mail an dessen Adresse - der
Portal-Admin sieht ihn nie.

**Unternehmen** (Core 1.3.5, Stufe 4): ein Zugang gehört der Organisation **in einem Unternehmen**.
Erster Zugang, letzter Admin, Verwalten - alles gilt je Organisation und Unternehmen; ein Portal-Admin
von BIT-TAG sieht und verwaltet keine Zugänge derselben Organisation bei OpenMoto.

**Rennen.** Wer einen Admin macht oder nimmt, sperrt zuerst die Organisation
(`access.lock_organization`) - so bleiben nie null Admins und werden nie zwei „Erste“ Admin.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts import throttle
from core.backend.accounts.password_reset import send_login_link
from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from core.backend.platform.models import PortalAccount
from core.backend.platform.portal import (
    PortalAccountError,
    create_portal_user,
    has_login_link,
    issue_login_link,
    login_link_url,
)
from modules.crm.public import contact_for_portal, organization_fits_company

from .access import (
    ADMIN,
    DEFAULT,
    MODULE,
    Rights,
    RightsError,
    check_grant,
    check_last_admin,
    has_admin,
    parse_rights,
    portal_scope,
    rights_of,
    save_rights,
    access_of,
)
from . import access as rules
from . import state
from .models import PortalAccess

User = get_user_model()

#: So viele neue Zugänge legt eine Organisation im Portal je Stunde höchstens an.
CREATE_LIMIT = 10
CREATE_WINDOW = timedelta(hours=1)
#: So lange (Sekunden) nach einer erneuten Einladung im Portal geht keine weitere an denselben Zugang.
REINVITE_PAUSE = 5 * 60
#: Was als Recht in einer Anfrage stehen kann.
RIGHT_KEYS = ("admin", "projects", "invoices", "read_only", "manage_accounts")


def mail_ready() -> bool:
    from django.conf import settings

    return bool(getattr(settings, "MAIL_CONFIGURED", False))


def two_factor_enabled(user) -> bool:
    from core.backend.accounts.two_factor import enabled

    return enabled(user)


def account_out(account: PortalAccount, *, team: bool = False) -> dict:
    """Ein Zugang für die Liste. Nur das Team sieht Benutzername, Anmeldelink und Passwortstand."""
    user = account.user
    access = access_of(account)
    out = {
        "id": user.pk, "email": user.email, "first_name": user.first_name, "last_name": user.last_name,
        "active": user.is_active, "created_at": account.created_at.isoformat(),
        "last_login": user.last_login.isoformat() if user.last_login else None,
        "rights": rights_of(account).out(), "contact_id": access.contact_id,
        # Zweiter Faktor eingerichtet (Core 1.3.8) - ein Punkt in der Liste, zurücksetzen nur das Team.
        "two_factor": two_factor_enabled(user),
    }
    if team:
        out.update({
            "username": user.username,
            # Das Unternehmen des Zugangs (Stufe 4) - die Liste zeigt es, wenn es mehrere gibt.
            "company_id": str(account.company_id),
            # Anmeldelink (Kunden-Portal 0.4.1): hat der Kunde schon ein eigenes Passwort, gibt es einen gültigen Link?
            "password_set": user.has_usable_password(),
            "link_active": has_login_link(user),
        })
    return out


def accounts_of(organization_id, company_ids=None):
    """Die Zugänge einer Organisation - mit `company_ids` nur die dieser Unternehmen (Stufe 4)."""
    query = PortalAccount.objects.select_related("user", "company").filter(module=MODULE, subject=str(organization_id))
    if company_ids is not None:
        query = query.filter(company_id__in=[str(c) for c in company_ids])
    return query.order_by("user__first_name", "user__last_name", "user__username")


def find_in(organization_id, company_id, user_id) -> PortalAccount:
    """Ein Zugang **dieser** Organisation in **diesem** Unternehmen - ein fremder ergibt 404, wie einer, den es nicht gibt."""
    account = accounts_of(organization_id, [company_id]).filter(user_id=user_id).first()
    if account is None:
        raise HttpError(404, tr("Diesen Zugang gibt es nicht."))
    return account


def free_username(email: str) -> str:
    """Ein Benutzername aus der Adresse - ist er vergeben, mit Zahl dahinter. Still: nichts verrät, wen es gibt."""
    base = (email or "").strip().lower()[:140] or "kunde"
    name, n = base, 1
    while User.objects.filter(username__iexact=name).exists():
        n += 1
        name = f"{base}-{n}"
    return name


def end_sessions(user) -> None:
    """Gesperrt heißt sofort: offene Sitzungen enden."""
    from .activity import end_sessions as end

    end(user)


def check_fits(organization_id, company) -> None:
    """
    Gehört die Organisation zu diesem Unternehmen (Stufe 4)? Bei getrennter Kundenkartei nur die eigenen,
    bei gemeinsamer jede - dieselbe Regel wie für Tickets (`organization_fits_company`). Sonst 400.
    """
    if not organization_fits_company(organization_id, getattr(company, "pk", company)):
        raise HttpError(400, tr("Diese Organisation gibt es nicht."))


@transaction.atomic
def create_access(*, organization_id: str, company, email: str, first_name: str = "", last_name: str = "",
                  username: str | None = None, rights=None, created_by=None, password: str | None = None,
                  manager: Rights | None = None, confirmed: bool = True) -> PortalAccount:
    """
    Einen Zugang anlegen - ohne Passwort (Anmeldelink) oder, wer sich selbst registriert (Einladung,
    Stufe 2), mit seinem eigenen nach Djangos Regeln - verknüpft mit einem Kontakt der Organisation
    (gleiche Adresse, sonst neu). Er gehört `company` (Stufe 4); hat die Organisation dort noch keinen
    Admin, wird er es - nur nicht, wenn ihn ein Verwalter ohne Adminrecht anlegt (`manager`, er gibt
    nie mehr, als er hat) oder die Adresse unbestätigt ist (`confirmed=False`: selbst gewählt bei einer
    Einladung ohne Adresse). Eine unbestätigte Adresse übernimmt auch keinen vorhandenen Kontakt.

    Ein neuer Kontakt steht im CRM als „unbestätigt“, wenn niemand die Adresse geprüft hat: selbst
    gewählt (`confirmed=False`) oder eingetragen von einem Verwalter des Kunden (`manager`) - der kann
    jede Adresse eintragen. Eine solche Adresse ordnet keine Mail und kein Formular zu, bis das Team
    sie bestätigt (`crm.public.contact_by_email`). Was das Team selbst einträgt, gilt als bestätigt.
    """
    check_fits(organization_id, company)
    email = (email or "").strip()
    if email:
        try:
            validate_email(email)
        except ValidationError as error:
            raise HttpError(400, tr("Diese E-Mail-Adresse stimmt nicht.")) from error
        if accounts_of(organization_id, [company.pk]).filter(user__email__iexact=email).exists():
            raise HttpError(400, tr("Für diese E-Mail-Adresse gibt es schon einen Zugang."))
    try:
        user = create_portal_user(
            username=username if username is not None else free_username(email), email=email, password=password,
            first_name=first_name, last_name=last_name, module=MODULE, subject=str(organization_id),
            created_by=created_by, company=company,
        )
    except PortalAccountError as error:
        raise HttpError(400, str(error)) from error
    rules.lock_organization(organization_id, company.pk)
    may_admin = confirmed and (manager is None or manager.admin)
    first = may_admin and not has_admin(organization_id, company.pk)
    given = ADMIN if first else (rights or DEFAULT)
    contact = contact_for_portal(organization_id, email=email, first_name=first_name, last_name=last_name,
                                 user=created_by, reuse=confirmed,
                                 confirmed=confirmed and manager is None) if email else None
    PortalAccess.objects.create(account=user.portal_account, contact_id=contact or "", **given.fields())
    state.sync(organization_id)
    return user.portal_account


def change(account: PortalAccount, body: dict, *, manager=None, team: bool = False, request=None) -> PortalAccount:
    """
    Rechte und Sperre eines Zugangs ändern. `manager`: die Rechte dessen, der im Portal verwaltet
    (`None` fürs Team). Mehr Rechte und andere Rechte nur frisch angemeldet.
    """
    if "active" in body and not isinstance(body["active"], bool):
        raise HttpError(400, tr("„active“ muss wahr oder falsch sein."))
    with transaction.atomic():
        rules.lock_organization(account.subject, account.company_id)
        access = PortalAccess.objects.select_for_update().filter(account=account).first() or access_of(account)
        account.user.refresh_from_db(fields=["is_active"])
        before = rights_of(account)
        after = before
        if any(key in body for key in RIGHT_KEYS):
            require_recent_login(request)
            try:
                after = parse_rights(body, account.subject, before, account.company_id)
            except RightsError as error:
                raise HttpError(400, str(error)) from error
        if manager is not None:
            check_grant(manager, before, after)
        lock = "active" in body and body["active"] is not True
        unlock = body.get("active") is True and not account.user.is_active
        if unlock:
            # Entsperren gibt einem Menschen den Zugang zurück - wie Anlegen nur frisch angemeldet.
            require_recent_login(request)
            if not team and access.locked_by_team:
                raise HttpError(403, tr("Diesen Zugang hat unser Team gesperrt - bitte wenden Sie sich an uns."))
        check_last_admin(access, losing=(before.admin and not after.admin) or (lock and account.user.is_active),
                         only_account_ok=team and lock)
        if after != before:
            save_rights(access, after)
        if "active" in body and account.user.is_active != (body["active"] is True):
            account.user.is_active = body["active"] is True
            account.user.save(update_fields=["is_active"])
            # Wer sperrt, steht an der Sperre: die des Teams hebt nur das Team auf.
            access.locked_by_team = team and not account.user.is_active
            access.save(update_fields=["locked_by_team", "updated_at"])
            if not account.user.is_active:
                end_sessions(account.user)
            state.sync(account.subject)
    return account


def remove(account: PortalAccount, *, manager=None, team: bool = False) -> None:
    """Das Konto geht, seine Tickets und Antworten bleiben (ohne Namen). Der letzte Admin bleibt."""
    with transaction.atomic():
        rules.lock_organization(account.subject, account.company_id)
        access = access_of(account)
        if manager is not None:
            check_grant(manager, rights_of(account), rights_of(account))
        check_last_admin(access, losing=True, only_account_ok=team)
        subject = account.subject
        account.user.delete()
        state.sync(subject)


# --- Im Portal ------------------------------------------------------------------

accounts_router = Router(auth=django_auth)


def _manager(request):
    scope = portal_scope(request)
    scope.require_manage()
    return scope


@accounts_router.get("")
def list_accounts(request):
    """Die Zugänge der eigenen Organisation, dazu die Projekte, die man vergeben kann."""
    scope = _manager(request)
    return {
        "accounts": [account_out(a) for a in accounts_of(scope.organization_id, [scope.company_id])],
        "projects": [{key: p[key] for key in ("id", "number", "name", "support")} for p in scope.choices()],
        "me": {"id": request.user.pk, "rights": scope.rights.out()},
        "mail_ready": mail_ready(),
    }


@accounts_router.post("")
def create(request, body: dict = Body(...)):
    """Ein neuer Zugang: Name, E-Mail, Rechte - die Einladung mit Anmeldelink geht an seine Adresse."""
    scope = _manager(request)
    require_recent_login(request)
    email = str(body.get("email") or "").strip()
    if not email:
        raise HttpError(400, tr("Die E-Mail-Adresse fehlt - an sie geht die Einladung."))
    try:
        rights = parse_rights(body, scope.organization_id, DEFAULT, scope.company_id)
    except RightsError as error:
        raise HttpError(400, str(error)) from error
    check_grant(scope.rights, None, rights)
    # Ueber die Zeit gezaehlt, nicht an den Zeilen: Anlegen und Loeschen setzt die Bremse nicht zurueck.
    if throttle.too_often(f"kundenportal.create:{scope.organization_id}:{scope.company_id}", CREATE_LIMIT, CREATE_WINDOW):
        raise HttpError(429, tr("Zu viele neue Zugänge in kurzer Zeit. Bitte später noch einmal."))
    account = create_access(organization_id=scope.organization_id, company=scope.account.company, email=email,
                            first_name=str(body.get("first_name") or "")[:150],
                            last_name=str(body.get("last_name") or "")[:150], rights=rights, created_by=request.user,
                            manager=scope.rights)
    invited = False
    if mail_ready():
        secret = issue_login_link(account.user, created_by=request.user)
        invited = send_login_link(account.user, login_link_url(secret, request, company=account.company))
    return {"account": account_out(account), "invited": invited}


@accounts_router.post("/{user_id}/invite")
def reinvite(request, user_id: int):
    """
    Die Einladung erneut senden (Stufe 2): ein neuer Anmeldelink per Mail an die Adresse des Zugangs -
    der alte gilt danach nicht mehr. Der Verwalter sieht den Link nie. Frisch angemeldet (ein Geheimnis
    entsteht), nur für Zugänge, die er verwalten darf, und nur einmal je `REINVITE_PAUSE` und Zugang.
    """
    from django.core.cache import cache

    scope = _manager(request)
    require_recent_login(request)
    account = find_in(scope.organization_id, scope.company_id, user_id)
    check_grant(scope.rights, rights_of(account), rights_of(account))
    if not account.user.is_active:
        raise HttpError(400, tr("Ein gesperrter Zugang bekommt keine Einladung."))
    if not account.user.email or not mail_ready():
        raise HttpError(400, tr("Die Einladung ging nicht hinaus. Bitte wenden Sie sich an unser Team."))
    pause = f"kundenportal-reinvite:{account.user_id}"
    if not cache.add(pause, True, REINVITE_PAUSE):
        raise HttpError(429, tr("Die Einladung ist eben erst hinausgegangen. Bitte später noch einmal."))
    secret = issue_login_link(account.user, created_by=request.user)
    if not send_login_link(account.user, login_link_url(secret, request, company=account.company)):
        cache.delete(pause)
        raise HttpError(400, tr("Die Einladung ging nicht hinaus. Bitte wenden Sie sich an unser Team."))
    return {"ok": True, "account": account_out(account)}


@accounts_router.put("/{user_id}")
def update(request, user_id: int, body: dict = Body(...)):
    """Rechte ändern (frisch angemeldet) oder sperren/entsperren - nur in der eigenen Organisation."""
    scope = _manager(request)
    account = find_in(scope.organization_id, scope.company_id, user_id)
    if account.user_id == request.user.pk and "active" in body:
        raise HttpError(400, tr("Den eigenen Zugang sperren Sie nicht selbst."))
    change(account, body, manager=scope.rights, request=request)
    return {"account": account_out(account)}


@accounts_router.delete("/{user_id}")
def delete(request, user_id: int):
    scope = _manager(request)
    account = find_in(scope.organization_id, scope.company_id, user_id)
    if account.user_id == request.user.pk:
        raise HttpError(400, tr("Den eigenen Zugang löschen Sie nicht selbst."))
    remove(account, manager=scope.rights)
    return {"ok": True}
