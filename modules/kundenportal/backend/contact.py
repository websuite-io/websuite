"""
Der Ansprechpartner im Portal (Kunden-Portal 0.5, gewünscht am 26.10.2026).

Unten in der Seitenleiste des Portals die Karte „Ihr Ansprechpartner“: Name, Rolle, Foto, Telefon
als `tel:`-Link, ein Knopf „WhatsApp“ (`https://wa.me/<Nummer>`, optional mit vorbelegtem Text),
optional die E-Mail.

- **Vorgabe** für alle Kunden (`PortalContact`, eine Zeile): CRM → Einstellungen → Kunden-Portal,
  nur Admins (`/api/kundenportal/contact`). Ihr Schalter `active` ist der Hauptschalter - aus heißt:
  keine Karte, auch nicht die einer Organisation.
- **Je Organisation** abweichend (`OrganizationContact`): an der Organisation im CRM, für jedes Konto
  mit Schreibrecht im CRM (`may_edit`) - wer die Organisation bearbeiten darf, pflegt auch, wen ihr
  Kunde anruft. Ein eigener Eintrag ersetzt die Vorgabe ganz.
- **Portal** (`/api/portal/contact`): der Ansprechpartner der eigenen Organisation, sonst die
  Vorgabe - nie der einer anderen; in der Kundenansicht des Teams ebenso.

**Je Unternehmen** (Core 1.3.5, Stufe 4): Vorgabe und eigener Eintrag einer Organisation gelten je
Unternehmen - der Kunde sieht den Ansprechpartner des Unternehmens seines Zugangs. Das Team stellt den
des gewählten Unternehmens ein (unter „Alle“ das genannte, `company_id`).

**Foto - entschieden schlank:** kein zweiter Upload neben dem Profilbild, sondern ein Konto des Teams
wählen (`photo_user`) und dessen Profilbild zeigen. Dieselbe Datei, dieselben Regeln (PNG/JPEG/WebP,
≤ 2 MB, am Inhalt erkannt - `avatar_api`), dieselben Köpfe beim Ausliefern (`sandbox`, `nosniff`).
Ändert die Person ihr Bild, stimmt es auch im Portal; geht ihr Konto, fällt das Foto weg
(`SET_NULL`, die Datei löscht der Core). Nur Konten des Teams - nie ein Portal-Konto.

**Telefon:** gespeichert wie eingegeben (zum Lesen), geprüft und gewählt in E.164
(`normalize_phone`, nach `split_phone` des CRM: `+49 30 1234567`, `030 1234567`, `0049…`). Links baut
nur der Server (`links`), die Oberfläche reicht sie noch durch `safeHref`.
"""

import re
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, Http404
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.avatar_api import MIME, avatar_file
from core.backend.database.companies import creation_company
from core.backend.database.db_api import access_level
from core.backend.i18n import tr
from core.backend.platform.event_log import record
from core.backend.platform.portal import portal_account
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled
from modules.crm.public import organization_fits_company, organization_summary, split_phone

from .access import portal_scope
from .models import OrganizationContact, PortalContact

MODULE = "kundenportal"
#: Was das Team in der Kundenansicht braucht, um den Ansprechpartner zu sehen: die Organisation im CRM.
SEES_ORGANIZATION = ("crm",)
#: Die Felder, die man setzt - in dieser Reihenfolge im Formular.
FIELDS = ("name", "role", "phone", "whatsapp", "whatsapp_text", "email")
LIMITS = {"name": 150, "role": 150, "phone": 40, "whatsapp": 40, "whatsapp_text": 500, "email": 254}
#: Steuerzeichen haben in keinem Feld etwas zu suchen - auch nicht im WhatsApp-Text (Zeilenumbruch erlaubt).
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
CONTROL_LINE = re.compile(r"[\x00-\x1f\x7f]")
#: Was in einer Telefonnummer stehen darf, bevor sie zusammengeschoben wird.
PHONE_CHARS = re.compile(r"[+\d\s/().-]+")


class ContactError(ValueError):
    """Eine Eingabe stimmt nicht - die Meldung sagt was (400)."""


# --- Telefon ------------------------------------------------------------------------


def normalize_phone(raw: str) -> str:
    """
    `+49 30 1234567` -> `+49301234567` (E.164). Leer bleibt leer. Was sich nicht eindeutig deuten
    lässt, ist ein Fehler - nie still eine andere Nummer.
    """
    raw = (raw or "").strip()
    if not raw:
        return ""
    if CONTROL_LINE.search(raw) or not PHONE_CHARS.fullmatch(raw):
        raise ContactError(tr("Die Telefonnummer enthält Zeichen, die in keine Nummer gehören."))
    parts = split_phone(raw)
    if parts is None:
        raise ContactError(tr("Die Telefonnummer ist so nicht zu wählen - bitte mit Ländervorwahl, etwa +49 30 1234567."))
    e164 = f"{parts['phone_country']}{parts['phone_area']}{parts['phone_number']}"
    # E.164: höchstens 15 Ziffern.
    if not re.fullmatch(r"\+[1-9]\d{6,14}", e164):
        raise ContactError(tr("Die Telefonnummer ist so nicht zu wählen - bitte mit Ländervorwahl, etwa +49 30 1234567."))
    return e164


def whatsapp_link(number_e164: str, text: str = "") -> str:
    """`https://wa.me/<Ziffern ohne +>` - mit `?text=`, URL-kodiert, wenn es einen Text gibt."""
    digits = number_e164.lstrip("+")
    if not digits.isdigit():
        return ""
    link = f"https://wa.me/{digits}"
    return f"{link}?text={quote(text, safe='')}" if text else link


#: Zeichen, die in einem mailto:-Link Bedeutung haben (Kopfzeilen, Kodierung, Anker, Anfuehrung) -
#: `validate_email` laesst sie im lokalen Teil zu. In der Adresse eines Ansprechpartners haben sie nichts zu suchen.
MAILTO_SPECIAL = re.compile(r'[?&%#"\\\s]')


def check_email(value: str) -> None:
    """Eine Adresse, die als `mailto:` taugt - sonst `ValidationError`."""
    validate_email(value)
    if MAILTO_SPECIAL.search(value):
        raise ValidationError("mailto")


def links(contact) -> dict:
    """Die Links der Karte - leer, was es nicht gibt. Gespeichertes ist geprüft; trotzdem hier noch einmal."""
    def number(raw: str) -> str:
        try:
            return normalize_phone(raw)
        except ContactError:
            return ""

    out = {"tel": "", "whatsapp": "", "mailto": ""}
    phone = number(contact.phone)
    out["tel"] = f"tel:{phone}" if phone else ""
    whatsapp = number(contact.whatsapp) if contact.whatsapp else phone
    if whatsapp:
        out["whatsapp"] = whatsapp_link(whatsapp, contact.whatsapp_text)
    if contact.email:
        try:
            check_email(contact.email)
            out["mailto"] = f"mailto:{contact.email}"
        except ValidationError:
            pass
    return out


# --- Prüfen und speichern -------------------------------------------------------------


def team_accounts():
    """Konten des Teams - aktiv, kein Portal-Konto. Nur sie können das Foto stellen."""
    return get_user_model().objects.filter(is_active=True, portal_account__isnull=True)


def clean(body: dict) -> dict:
    """Die Felder aus einer Anfrage - geprüft, gesäubert. Fehlt eines, ist es leer."""
    if not isinstance(body, dict):
        raise ContactError(tr("Die Angaben fehlen."))
    values = {}
    for key in FIELDS:
        value = body.get(key)
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ContactError(tr("„{name}“ muss Text sein.", name=key))
        value = value.strip()
        if len(value) > LIMITS[key]:
            raise ContactError(tr("„{name}“ ist zu lang.", name=key))
        pattern = CONTROL if key == "whatsapp_text" else CONTROL_LINE
        if pattern.search(value):
            raise ContactError(tr("„{name}“ enthält Steuerzeichen.", name=key))
        values[key] = value
    for key in ("phone", "whatsapp"):
        normalize_phone(values[key])  # wirft, wenn sie nicht stimmt
    if values["email"]:
        try:
            check_email(values["email"])
        except ValidationError as error:
            raise ContactError(tr("Diese E-Mail-Adresse stimmt nicht.")) from error
    if values["whatsapp_text"] and not (values["whatsapp"] or values["phone"]):
        raise ContactError(tr("Für WhatsApp fehlt die Nummer."))
    photo = body.get("photo_user_id")
    if photo in (None, ""):
        values["photo_user"] = None
    else:
        if isinstance(photo, bool) or not isinstance(photo, (int, str)) or not str(photo).isdigit():
            raise ContactError(tr("Dieses Konto gibt es nicht."))
        user = team_accounts().filter(pk=int(photo)).first()
        if user is None:
            raise ContactError(tr("Dieses Konto gibt es nicht."))
        values["photo_user"] = user
    if not values["name"] and any(values[key] for key in ("role", "phone", "whatsapp", "email")):
        raise ContactError(tr("Der Name fehlt."))
    return values


def apply(contact, values: dict, user) -> None:
    for key, value in values.items():
        setattr(contact, key, value)
    contact.user = user if getattr(user, "is_authenticated", False) else None


# --- Ausgeben ---------------------------------------------------------------------------


def fields_out(contact) -> dict:
    """Für das Team (Formular): die gespeicherten Felder und das gewählte Konto."""
    photo = contact.photo_user if contact.photo_user_id else None
    return {**{key: getattr(contact, key) for key in FIELDS},
            "photo_user_id": photo.pk if photo else None,
            "photo": team_photo_url(photo)}


def photo_path(user):
    """Das Profilbild eines aktiven Kontos des Teams - oder None."""
    if user is None or not user.is_active or portal_account(user) is not None:
        return None
    return avatar_file(user)


def team_photo_url(user) -> str | None:
    path = photo_path(user)
    return f"/api/kundenportal/contact/photo/{int(user.pk)}?v={int(path.stat().st_mtime)}" if path else None


def portal_out(contact) -> dict:
    """Für den Kunden: was die Karte zeigt - ohne Kennung des Kontos hinter dem Foto."""
    path = photo_path(contact.photo_user) if contact.photo_user_id else None
    return {
        "name": contact.name, "role": contact.role, "phone": contact.phone, "email": contact.email,
        "photo": f"/api/portal/contact/photo?v={int(path.stat().st_mtime)}" if path else None,
        "links": links(contact),
    }


def portal_contact_summary(organization_id, company_id) -> dict | None:
    """Fuer die KI im Portal (`kundenportal.ki`): Name, Rolle, Telefon und E-Mail des Ansprechpartners - oder `None`."""
    contact = effective(organization_id, company_id)
    if contact is None:
        return None
    return {"name": contact.name, "role": contact.role, "phone": contact.phone, "email": contact.email}


def effective(organization_id, company_id) -> PortalContact | OrganizationContact | None:
    """
    Wen der Kunde dieser Organisation in diesem Unternehmen sieht: ihren eigenen, sonst die Vorgabe des
    Unternehmens - nichts, wenn dort aus.
    """
    if not company_id:
        return None
    default = PortalContact.objects.select_related("photo_user").filter(company_id=company_id).first()
    if default is None or not default.active:
        return None
    own = (OrganizationContact.objects.select_related("photo_user")
           .filter(organization_id=str(organization_id), company_id=company_id).first())
    if own is not None and own.name:
        return own
    return default if default.name else None


def team_choices() -> list[dict]:
    """Die Konten des Teams für die Wahl des Fotos - Name und ob es ein Bild gibt."""
    found = []
    for user in team_accounts().order_by("first_name", "last_name", "username"):
        name = " ".join(part for part in (user.first_name, user.last_name) if part) or user.get_username()
        found.append({"id": user.pk, "name": name, "photo": team_photo_url(user)})
    return found


# --- Rechte -----------------------------------------------------------------------------


def may_edit(user) -> bool:
    """Schreibrecht im CRM: wer die Organisation bearbeiten darf, pflegt auch ihren Ansprechpartner."""
    from core.backend.registry import TABLES

    if portal_account(user) is not None or not is_enabled("crm") or not is_allowed(user, "crm"):
        return False
    table = TABLES.get("crm_organizations")
    return table is not None and access_level(table, user) == "write"


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Den Ansprechpartner für alle Kunden stellt nur ein Administrator ein."))


def require_crm(request) -> None:
    """Sehen: wer das CRM sieht."""
    user = request.user
    if portal_account(user) is not None or not is_enabled("crm") or not is_allowed(user, "crm"):
        raise HttpError(403, tr("Den Ansprechpartner einer Organisation sieht nur, wer das CRM sieht."))


def require_edit(request) -> None:
    if not may_edit(request.user):
        raise HttpError(403, tr("Den Ansprechpartner ändert nur, wer im CRM schreiben darf."))


def find_organization(organization_id: str, company=None) -> dict:
    """Eine Organisation - mit `company` nur, wenn sie zu ihm gehören darf (getrennte Kartei: nur eigene)."""
    found = organization_summary(organization_id)
    if found is None or (company is not None and not organization_fits_company(found["id"], company.pk)):
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return found


def team_company(request, wanted=None):
    """Das Unternehmen, dessen Ansprechpartner das Team gerade einstellt: das gewählte, unter „Alle“ `company_id`."""
    return creation_company(request.user, wanted or None)


def serve(path) -> FileResponse:
    """Wie `avatar_api.get_avatar`: ein Bild, das nie als Seite läuft."""
    response = FileResponse(path.open("rb"), content_type=MIME[path.suffix[1:]])
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    response["Content-Disposition"] = "inline"
    return response


# --- Team: /api/kundenportal/contact ------------------------------------------------------

team_router = Router(auth=django_auth)


def default_out(company) -> dict:
    contact = PortalContact.load(company)
    return {"contact": {**fields_out(contact), "active": contact.active}, "team": team_choices(),
            "company_id": str(company.pk)}


@team_router.get("")
def get_default(request, company_id: str = ""):
    require_admin(request)
    return default_out(team_company(request, company_id))


@team_router.put("")
def put_default(request, body: dict = Body(...)):
    """Die Vorgabe für alle Kunden des Unternehmens - und der Hauptschalter `active`."""
    require_admin(request)
    company = team_company(request, body.get("company_id"))
    active = body.get("active", False)
    if not isinstance(active, bool):
        raise HttpError(400, tr("„{name}“ muss wahr oder falsch sein.", name="active"))
    try:
        values = clean(body)
    except ContactError as error:
        raise HttpError(400, str(error)) from error
    if active and not values["name"]:
        raise HttpError(400, tr("Der Name fehlt."))
    contact = PortalContact.load(company)
    apply(contact, values, request.user)
    contact.active = active
    contact.save()
    record("kundenportal.contact.changed", source=MODULE, actor=request.user,
           properties={"active": active, "company": str(company.pk)}, company=str(company.pk))
    return default_out(company)


def organization_out(request, organization_id: str, company) -> dict:
    own = (OrganizationContact.objects.select_related("photo_user")
           .filter(organization_id=organization_id, company=company).first())
    default = PortalContact.objects.filter(company=company).first()
    shown = effective(organization_id, company.pk)
    editable = may_edit(request.user)
    return {
        "own": fields_out(own) if own is not None else None,
        # Ist die Karte im Portal überhaupt an - und wen sieht der Kunde gerade?
        "active": bool(default and default.active),
        "shown": ({**portal_out(shown), "photo": team_photo_url(shown.photo_user) if shown.photo_user_id else None,
                   "own": isinstance(shown, OrganizationContact)} if shown is not None else None),
        "can_edit": editable,
        "team": team_choices() if editable else [],
        "company_id": str(company.pk),
    }


@team_router.get("/organizations/{organization_id}")
def get_organization(request, organization_id: str, company_id: str = ""):
    require_crm(request)
    company = team_company(request, company_id)
    organization = find_organization(organization_id, company)
    return organization_out(request, organization["id"], company)


@team_router.put("/organizations/{organization_id}")
def put_organization(request, organization_id: str, body: dict = Body(...)):
    """Ein eigener Ansprechpartner für diese Organisation - ersetzt die Vorgabe."""
    require_edit(request)
    company = team_company(request, body.get("company_id"))
    organization = find_organization(organization_id, company)
    try:
        values = clean(body)
    except ContactError as error:
        raise HttpError(400, str(error)) from error
    if not values["name"]:
        raise HttpError(400, tr("Der Name fehlt."))
    contact = OrganizationContact.objects.filter(organization_id=organization["id"], company=company).first() \
        or OrganizationContact(organization_id=organization["id"], company=company)
    apply(contact, values, request.user)
    contact.save()
    record("kundenportal.contact.changed", source=MODULE, subject_type="crm.organization",
           subject_id=organization["id"], actor=request.user, properties={"company": str(company.pk)},
           company=str(company.pk))
    return organization_out(request, organization["id"], company)


@team_router.delete("/organizations/{organization_id}")
def delete_organization(request, organization_id: str, company_id: str = ""):
    """Zurück zur Vorgabe."""
    require_edit(request)
    company = team_company(request, company_id)
    organization = find_organization(organization_id, company)
    OrganizationContact.objects.filter(organization_id=organization["id"], company=company).delete()
    record("kundenportal.contact.removed", source=MODULE, subject_type="crm.organization",
           subject_id=organization["id"], actor=request.user, properties={"company": str(company.pk)},
           company=str(company.pk))
    return organization_out(request, organization["id"], company)


@team_router.get("/photo/{user_id}")
def team_photo(request, user_id: int):
    """Das Profilbild eines Kontos des Teams - für die Vorschau der Karte; nur wer das CRM sieht."""
    require_crm(request)
    path = photo_path(team_accounts().filter(pk=user_id).first())
    if path is None:
        raise Http404
    return serve(path)


# --- Portal: /api/portal/contact --------------------------------------------------------------

portal_router = Router(auth=django_auth)


@portal_router.get("")
def portal_contact(request):
    """Der Ansprechpartner der eigenen Organisation, sonst die Vorgabe des Unternehmens - `null`, wenn aus."""
    scope = portal_scope(request, preview_modules=SEES_ORGANIZATION)
    contact = effective(scope.organization_id, scope.company_id)
    return {"contact": portal_out(contact) if contact is not None else None}


@portal_router.get("/photo")
def portal_photo(request):
    """Das Foto des eigenen Ansprechpartners - kein anderes Bild, keine Kennung in der Adresse."""
    scope = portal_scope(request, preview_modules=SEES_ORGANIZATION)
    contact = effective(scope.organization_id, scope.company_id)
    path = photo_path(contact.photo_user) if contact is not None and contact.photo_user_id else None
    if path is None:
        raise Http404
    return serve(path)
