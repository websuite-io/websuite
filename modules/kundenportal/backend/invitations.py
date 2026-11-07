"""
Einladungslinks (Kunden-Portal 0.5, Stufe 2) - der Kunde legt sich seinen Zugang selbst an.

**Das Team** (Admins, im CRM an der Organisation; Endpunkte in `api.py` unter `/api/kundenportal`,
nur mit Sitzung) erstellt einen Link für **jede** Organisation, auf Wunsch per Mail an die
vorgeschlagene Adresse, sieht die offenen und widerruft sie. Erstellen verlangt eine frische
Anmeldung: es entsteht ein Geheimnis, das die Daten einer Organisation öffnet.

**Der Eingeladene** öffnet `/kundenportal/registrieren#<geheimnis>` und erreicht ohne Anmeldung
genau zwei Endpunkte (`register_router`, `public=True`), beide im Sicherheitsvertrag (`ANONYMOUS`):

- `POST /api/kundenportal/register/check` - gilt der Link? Dann der Name der Organisation und die
  vorgeschlagenen Werte; sonst dieselbe Meldung für unbekannt, abgelaufen, widerrufen, verbraucht.
- `POST /api/kundenportal/register` - Zugang anlegen, anmelden, Link verbraucht.

Das Geheimnis kommt im Rumpf (nicht in der Adresse: kein Protokoll, kein `Referer`) und steht in
der Datenbank nur als SHA-256 (`new_secret`/`digest` des Core, wie Anmeldelinks und Schlüssel).
CSRF prüft die Tür für öffentliche Router (`module_gate.py`, Login-CSRF wie `/api/auth/link`), die
Bremse gegen Raten zählt jeden ungültigen Link je Adresse (`throttle`, wie beim Anmeldelink).

Welche Rechte der neue Zugang bekommt (entschieden am 26.10.2026):

- Hat die Organisation noch keinen aktiven Portal-Admin, wird er es - der Erste einer Organisation ist
  ihr Portal-Admin (Plan), gleich was die Einladung sagt. Das Team lädt den Hauptkontakt ein.
- **Adresse** (entschieden am 27.10.2026): Nennt die Einladung eine Adresse, gilt sie nur für diese
  (verglichen ohne Groß-/Kleinschreibung) - das Team hat sie gewählt, die Mail ging dorthin. Ohne
  Adresse ist die selbst gewählte unbestätigt: der Zugang wird dann **nicht** von selbst Portal-Admin
  und übernimmt keinen vorhandenen Kontakt im CRM (es entsteht ein neuer); Rechte wie vom Team
  vorgegeben, sonst `DEFAULT`. Admin macht ihn danach das Team.
- Sonst die Rechte, die das Team beim Erstellen vorgab; ohne Vorgabe `DEFAULT` (alle Projekte, keine
  Rechnungen, schreibend) - dieselbe Vorgabe wie für einen Zugang, den der Portal-Admin oder das Team
  anlegt. Nicht das Engste (`NARROWEST`, keine Projekte, nur lesen): ein Zugang, der nichts sieht,
  wäre für den Eingeladenen nutzlos, und die Einladung kommt vom Team, das sie bewusst erstellt hat.
  Rechnungen bleiben zu; mehr gibt der Portal-Admin oder das Team danach.

**Unternehmen** (Core 1.3.5, Stufe 4): eine Einladung gehört einem Unternehmen - der neue Zugang
auch. Der Link steht unter dessen Portal-Adresse, die Mail kommt von dessen Absender. Unter der
Portal-Adresse eines **anderen** Unternehmens gilt der Link nicht (dieselbe neutrale Antwort wie für
einen unbekannten) - eine Einladung von A legt nie einen Zugang bei B an.

Ein Portal-Konto bleibt nie `is_staff` (`PortalAccount.save`); der Benutzername entsteht still aus
der Adresse (`free_username`) - nichts verrät, welche Namen es gibt.
"""

from datetime import timedelta

from django.contrib.auth import login
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError

from core.backend.accounts import throttle
from core.backend.accounts.password_reset import greeting
from core.backend.accounts.reauth import mark_fresh
from core.backend.i18n import override, recipient_language, tr
from core.backend.platform.access import digest, new_secret
from core.backend.platform.event_log import record
from core.backend.platform.portal_brand import (company_for_host, host_allows, look, mail_label, mail_sender,
                                                portal_base)
from modules.crm.public import organization_summary

from . import accounts, state
from .access import Rights
from .models import Invitation

MODULE = "kundenportal"
#: Unter diesem Namen zählt die Bremse ungültige Einladungslinks - je Adresse, es gibt keinen Benutzernamen.
THROTTLE = "#einladung"
#: So viele offene Einladungen hat eine Organisation höchstens - gegen versehentliches Fluten.
OPEN_LIMIT = 20


def neutral() -> HttpError:
    """Dieselbe Antwort für unbekannt, abgelaufen, widerrufen und verbraucht - nichts über die Organisation."""
    return HttpError(400, tr("Dieser Einladungslink gilt nicht (mehr). Bitte fragen Sie nach einem neuen."))


def register_url(secret: str, request=None, *, company=None) -> str:
    """
    Hinter `#`: der Browser schickt das Geheimnis nie mit - kein Protokoll, kein `Referer`. Unter der
    Portal-Adresse des Unternehmens, wenn es eine hat (`portal_base`) - nie aus dem Host der Anfrage.
    """
    return f"{portal_base(company, request)}/kundenportal/registrieren#{secret}"


# --- Team ------------------------------------------------------------------------------


def invitation_out(invitation: Invitation) -> dict:
    by = invitation.created_by
    return {
        "id": str(invitation.id), "email": invitation.email, "first_name": invitation.first_name,
        "last_name": invitation.last_name, "created_at": invitation.created_at.isoformat(),
        "expires_at": invitation.expires_at.isoformat(),
        "created_by": (" ".join(filter(None, [by.first_name, by.last_name])) or by.get_username()) if by else "",
        "rights": Rights.from_fields(invitation.rights).out() if invitation.rights else None,
    }


def create(*, organization_id: str, company, email: str = "", first_name: str = "", last_name: str = "",
           contact_id: str = "", rights: Rights | None = None, created_by=None) -> tuple[Invitation, str]:
    """Eine Einladung anlegen - das Geheimnis kommt nur hier im Klartext zurück, gespeichert wird sein Hash."""
    email = (email or "").strip()[:254]
    if email:
        try:
            validate_email(email)
        except ValidationError as error:
            raise HttpError(400, tr("Diese E-Mail-Adresse stimmt nicht.")) from error
    if state.open_invitations(organization_id).count() >= OPEN_LIMIT:
        raise HttpError(400, tr("Diese Organisation hat schon {count} offene Einladungen. Bitte erst welche widerrufen.",
                                count=OPEN_LIMIT))
    secret = new_secret()
    invitation = Invitation.objects.create(
        organization_id=str(organization_id), company=company, key_hash=digest(secret), email=email,
        first_name=(first_name or "").strip()[:150], last_name=(last_name or "").strip()[:150],
        contact_id=str(contact_id or "")[:64], rights=rights.fields() if rights is not None else None,
        created_by=created_by, expires_at=timezone.now() + timedelta(days=Invitation.VALID_DAYS),
    )
    state.sync(organization_id)
    return invitation, secret


def revoke(invitation: Invitation) -> None:
    if invitation.revoked_at is None and invitation.used_at is None:
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=["revoked_at"])
    state.sync(invitation.organization_id)


def send(invitation: Invitation, url: str, organization_name: str) -> bool:
    """
    Die Einladung per Mail an die vorgeschlagene Adresse - `False`, wenn sie nicht hinausging. Es gibt
    noch kein Konto mit eigener Sprache: die Sprache dessen, der einlädt (`recipient_language`).
    """
    import logging

    from django.core.mail import EmailMessage

    if not invitation.email or not accounts.mail_ready():
        return False
    name = mail_label(invitation.company)
    with override(recipient_language(None)):
        hello = greeting(invitation.first_name, fallback=tr("Guten Tag,"))
        subject = tr("Ihre Einladung zu {name}", name=name)
        lines = [hello, "", tr("Sie sind eingeladen, sich für {organization} einen Zugang zu {name} anzulegen. "
                                  "Mit diesem Link geht es los:", organization=organization_name, name=name),
                 url, "", tr("Der Link gilt {days} Tage und nur einmal. Bewahren Sie ihn wie ein Passwort auf.",
                             days=Invitation.VALID_DAYS), "", f"– {name}"]
    try:
        EmailMessage(subject, "\n".join(lines), from_email=mail_sender(invitation.company), to=[invitation.email]).send()
    except Exception as error:  # eine kaputte Mail ist kein Absturz
        logging.getLogger(__name__).warning("Einladung nicht verschickt: %s", error)
        return False
    return True


# --- Ohne Anmeldung ----------------------------------------------------------------------

register_router = Router(auth=None)


def _valid(secret: str, *, lock: bool = False, request=None) -> Invitation | None:
    """
    Die Einladung zu einem Geheimnis - nur, wenn sie noch gilt, ihre Organisation noch da ist und die
    Adresse nicht das Portal eines anderen Unternehmens ist (Stufe 4).
    """
    if not isinstance(secret, str) or not secret or len(secret) > 200:
        return None
    query = state.open_invitations().select_related("company").filter(key_hash=digest(secret))
    if lock:
        query = query.select_for_update(of=("self",))
    invitation = query.first()
    if invitation is None or organization_summary(invitation.organization_id) is None:
        return None
    host_company = company_for_host(request)
    if host_company is not None and host_company.pk != invitation.company_id:
        return None
    return invitation


def _checked(request, body: dict) -> Invitation:
    """Bremse zuerst, dann das Geheimnis - ein ungültiges zählt als Fehlversuch."""
    if throttle.blocked(request, THROTTLE):
        raise HttpError(429, throttle.message())
    invitation = _valid(body.get("secret"), request=request)
    if invitation is None:
        throttle.failed(request, THROTTLE)
        raise neutral()
    return invitation


@register_router.post("/check")
def check(request, body: dict = Body(...)):
    """
    Gilt der Link? Nur dann der Name der Organisation, was das Team vorschlägt und das Aussehen des
    Unternehmens (Name, Farbe, Logo - `null` bei nur einem).
    """
    invitation = _checked(request, body)
    organization = organization_summary(invitation.organization_id)
    return {"organization": organization["name"], "email": invitation.email,
            "first_name": invitation.first_name, "last_name": invitation.last_name,
            "company": look(invitation.company)}


@register_router.post("")
def register(request, body: dict = Body(...)):
    """
    Den Zugang anlegen und anmelden - der Link ist danach verbraucht. Rechte siehe oben; der Kontakt
    im CRM ist einer **dieser** Organisation mit derselben Adresse, sonst ein neuer (`contact_for_portal`).
    """
    _checked(request, body)
    email = str(body.get("email") or "").strip()
    first_name = str(body.get("first_name") or "").strip()[:150]
    last_name = str(body.get("last_name") or "").strip()[:150]
    password = body.get("password")
    if not email:
        raise HttpError(400, tr("Die E-Mail-Adresse fehlt."))
    if not first_name and not last_name:
        raise HttpError(400, tr("Bitte geben Sie Ihren Namen an."))
    if not isinstance(password, str) or not password:
        raise HttpError(400, tr("Das Passwort fehlt."))
    if password != body.get("password2"):
        raise HttpError(400, tr("Die beiden Passwörter stimmen nicht überein."))
    with transaction.atomic():
        # Noch einmal, gesperrt: zwei gleichzeitige Anfragen mit demselben Link legen nur einen Zugang an.
        invitation = _valid(body.get("secret"), lock=True, request=request)
        if invitation is None:
            raise neutral()
        # Mit Adresse gilt die Einladung nur fuer diese (das Team hat sie gewaehlt, die Mail ging dorthin).
        invited = (invitation.email or "").strip()
        if invited and email.casefold() != invited.casefold():
            raise HttpError(400, tr("Diese Einladung gilt für eine andere E-Mail-Adresse."))
        account = accounts.create_access(
            organization_id=invitation.organization_id, company=invitation.company, email=invited or email,
            first_name=first_name, last_name=last_name, rights=Rights.from_fields(invitation.rights),
            created_by=invitation.created_by, password=password, confirmed=bool(invited),
        )
        # Dieselbe Regel wie jede Anmeldung (`host_allows`): nie im Portal eines anderen Unternehmens -
        # in der Transaktion, damit dann auch kein Zugang bleibt.
        if not host_allows(request, account.user):
            raise neutral()
        invitation.used_at = timezone.now()
        invitation.used_by = account.user
        invitation.save(update_fields=["used_at", "used_by"])
        state.sync(invitation.organization_id)
    record("kundenportal.invitation.redeemed", source=MODULE, subject_type="crm.organization",
           subject_id=invitation.organization_id, actor=account.user, properties={"invitation": str(invitation.id)},
           company=str(invitation.company_id))
    login(request, account.user, backend="django.contrib.auth.backends.ModelBackend")
    mark_fresh(request)
    return {"ok": True}
