"""
Anfragen aus einem Formular der Webseite werden Tickets (Ticket 0.5).

- `GET/POST /api/tickets/webforms/forms`, `PATCH/DELETE …/forms/{id}`, `POST …/forms/{id}/token` - nur
  Administratoren: Formulare mit ihrer Adresse. Nur mit Sitzung (`session_only`) - die Adresse ist ein
  Eingang ohne Anmeldung -, Anlegen, Geheimnis, neue Adresse und Loeschen frisch angemeldet (Ticket 1.0).
- `POST /api/tickets/hook/{token}` - **oeffentlich, ohne CSRF** (`webhook=True`): OpnForm oder
  ein eigenes Formular schickt die Einsendung. Mit Geheimnis muss sie signiert sein.

Die E-Mail-Adresse eines Formulars kann jeder eintragen - sie ordnet nicht zu (wie eine nicht
bestaetigte Mail, Ticket 1.0): das Ticket bleibt ohne Organisation, sonst laege fremder Text im Portal
eines Kunden. Name, E-Mail, Firma, Telefon stehen in der Beschreibung; gehoert die Adresse einem
Kontakt (oder einer Organisation) im CRM (`crm.public.contact_by_email`), nennt die Beschreibung ihn -
zugeordnet wird von Hand. Die Antwort an den Absender nennt keine Nummer. Ohne Geheimnis ist die
Einsendung je Adresse gebremst (`HOOK_LIMIT`). Dieselbe Einsendung (`submission_id`) wird nur einmal
ein Ticket.

Je Unternehmen (Core 1.3.5, Stufe 3): ein Formular gehoert einem Unternehmen (beim Anlegen gewaehlt,
unter „Alle“ im Formular, sonst das gewaehlte); seine Tickets landen dort. Eine Organisation, die bei
getrennter Kartei einem anderen Unternehmen gehoert, bekommt das Ticket nicht - es bleibt ohne.
Formulare sieht und aendert ein Admin nur fuer die Unternehmen, die er gerade sieht.
"""


from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts import throttle
from core.backend.database import companies
from core.backend.platform import webforms
from modules.crm.public import contact_by_email, organization_fits_company

from .models import Ticket, TicketEvent, TicketForm, new_form_token
from core.backend.i18n import tr

router = Router(auth=django_auth)
hook_router = Router(auth=None)

#: Rolle → Feldnamen (nach `webforms.key`), wie sie in Formularen heissen.
ROLES = {
    "email": ("email", "emailadresse", "mail", "ihreemail", "ihreemailadresse"),
    "name": ("name", "vollername", "fullname", "ihrname", "vorundnachname"),
    "first_name": ("vorname", "firstname"),
    "last_name": ("nachname", "lastname"),
    "company": ("firma", "unternehmen", "company", "organisation"),
    "phone": ("telefon", "telefonnummer", "phone", "tel", "mobil", "handy"),
    "subject": ("betreff", "subject", "thema", "titel", "worumgehts"),
    "message": ("nachricht", "message", "anliegen", "beschreibung", "problem", "kommentar", "ihrenachricht"),
}
EXTERNAL_SOURCE = "webform"
#: Einsendungen je Formular ohne Geheimnis und Adresse in der Stunde - mit Geheimnis signiert der
#: eigene Server (OpnForm), dort zaehlt keine Adresse.
HOOK_LIMIT = 30


def require_admin(request, *, fresh: bool = False) -> None:
    """Nur Administratoren; `fresh`: was einen Eingang ohne Anmeldung oeffnet oder sein Geheimnis setzt."""
    from core.backend.accounts.reauth import require_recent_login

    if not request.user.is_staff:
        raise HttpError(403, tr("Formulare verwaltet nur ein Administrator."))
    if fresh:
        require_recent_login(request)


def form_out(form: TicketForm, request) -> dict:
    return {
        "id": str(form.id), "name": form.name, "priority": form.priority, "has_secret": bool(form.secret),
        "received_count": form.received_count,
        "last_received_at": form.last_received_at.isoformat() if form.last_received_at else None,
        "last_error": form.last_error,
        "webhook_url": request.build_absolute_uri(f"/api/tickets/hook/{form.token}"),
        "company_id": str(form.company_id), "company_name": form.company.name,
    }


def apply(form: TicketForm, body: dict) -> None:
    if "name" in body:
        form.name = str(body.get("name") or "").strip()[:200]
        if not form.name:
            raise HttpError(400, tr("Das Formular braucht einen Namen."))
    if "priority" in body:
        if body["priority"] not in dict(Ticket.PRIORITIES):
            raise HttpError(400, tr("Unbekannte Priorität."))
        form.priority = body["priority"]
    if "secret" in body and body["secret"] is not None:
        form.secret = str(body["secret"]).strip()[:200]


def visible_forms(request):
    """Die Formulare der Unternehmen, die das Konto gerade sieht."""
    return TicketForm.objects.filter(company_id__in=companies.visible_ids(request.user)).select_related("company")


def get_form(request, form_id: str) -> TicketForm:
    try:
        form = visible_forms(request).filter(pk=form_id).first()
    except (ValueError, ValidationError):
        form = None
    if form is None:
        raise HttpError(404, tr("Dieses Formular gibt es nicht."))
    return form


@router.get("/forms")
def list_forms(request):
    require_admin(request)
    return {"forms": [form_out(f, request) for f in visible_forms(request)]}


@router.post("/forms")
def create_form(request, body: dict = Body(...)):
    require_admin(request, fresh=True)
    # Je Unternehmen: das gewaehlte, unter „Alle“ das im Formular (`company_id`) - ein fremdes gibt es nicht.
    company = companies.creation_company(request.user, body.get("company_id") or None)
    form = TicketForm(user=request.user, name="", company=company)
    apply(form, {"name": "", **body})
    form.save()
    return form_out(form, request)


@router.patch("/forms/{form_id}")
def update_form(request, form_id: str, body: dict = Body(...)):
    require_admin(request, fresh="secret" in body)
    form = get_form(request, form_id)
    apply(form, body)
    form.save()
    return form_out(form, request)


@router.post("/forms/{form_id}/token")
def rotate_token(request, form_id: str):
    """Ein neuer Schluessel - die alte Adresse nimmt nichts mehr an."""
    require_admin(request, fresh=True)
    form = get_form(request, form_id)
    form.token = new_form_token()
    form.save(update_fields=["token", "updated_at"])
    return form_out(form, request)


@router.delete("/forms/{form_id}")
def delete_form(request, form_id: str):
    require_admin(request, fresh=True)
    get_form(request, form_id).delete()
    return {"ok": True}


def failed(form: TicketForm, status: int, message: str):
    TicketForm.objects.filter(pk=form.pk).update(last_error=message[:300])
    raise HttpError(status, message)


def crm_hint(owner: dict) -> str:
    """Wem die Adresse im CRM gehoert - als Hinweis fuer das Team, nicht als Zuordnung."""
    if not owner:
        return ""
    from django.apps import apps

    Organization = apps.get_model("crm", "Organization")
    Contact = apps.get_model("crm", "Contact")
    organization = Organization.objects.filter(pk=owner.get("organization_id")).first()
    contact = Contact.objects.filter(pk=owner.get("contact_id")).first() if owner.get("contact_id") else None
    who = " ".join(filter(None, (getattr(contact, "first_name", ""), getattr(contact, "last_name", ""))))
    where = getattr(organization, "display_id", "") or ""
    label = ", ".join(filter(None, (who, f"{organization.name} {where}".strip() if organization else "")))
    return tr("Im CRM: {label} - nicht bestätigt, bitte von Hand zuordnen.", label=label) if label else ""


def receive(form: TicketForm, payload: dict) -> dict:
    values = webforms.fields(payload)
    person = {role: webforms.pick(values, names) for role, names in ROLES.items()}
    name = person["name"] or " ".join(filter(None, (person["first_name"], person["last_name"])))
    if not (person["message"] or person["subject"] or person["email"]):
        raise ValueError(tr("Die Einsendung hat weder Nachricht noch Betreff noch E-Mail."))
    owner = contact_by_email(person["email"]) or {}
    if owner and not organization_fits_company(owner.get("organization_id"), form.company_id):
        owner = {}  # eine Organisation eines anderen Unternehmens (getrennte Kartei): kein Hinweis
    title = person["subject"] or (person["message"].splitlines()[0][:80] if person["message"] else "")
    title = title or f"Anfrage über „{form.name}“"
    sender = [f"{label}: {value}" for label, value in (
        ("Name", name), ("E-Mail", person["email"]), ("Firma", person["company"]), ("Telefon", person["phone"]),
    ) if value]
    known_roles = {k for names in ROLES.values() for k in names}
    others = [f"{field}: {value}" for field, value in values.items()
              if value and webforms.key(field) not in known_roles]
    description = "\n\n".join(part for part in (
        person["message"], "\n".join(sender), "\n".join(others), crm_hint(owner), f"Formular: {form.name}",
    ) if part)
    submission = webforms.text(payload.get("submission_id"))[:60]
    if submission:
        # Dieselbe Einsendung noch einmal, das Ticket ist inzwischen zusammengefuehrt (Ticket 0.6).
        from .models import TicketAlias

        alias = TicketAlias.objects.filter(external_source=EXTERNAL_SOURCE, external_id=f"{form.id}:{submission}").first()
        if alias is not None:
            return {"created": False}
    ticket = Ticket(
        title=title[:300], description=description[:20_000], priority=form.priority, company_id=form.company_id,
        external_source=EXTERNAL_SOURCE if submission else "",
        external_id=f"{form.id}:{submission}" if submission else "",
    )
    try:
        with transaction.atomic():
            ticket.save()
    except IntegrityError:
        # `all_objects`: auch ein Ticket im Papierkorb (Core 1.3.8) traegt die Kennung der Einsendung.
        existing = Ticket.all_objects.filter(external_source=EXTERNAL_SOURCE, external_id=ticket.external_id).first()
        if existing is None:
            raise
        return {"created": False}
    # Im Verlauf steht der Absender, nicht „Jemand“ - ohne Herkunft (`source`), damit Deck oder
    # Helpdesk das Ticket wie jedes hier angelegte uebernehmen.
    sender_name = (name or person["email"] or form.name)[:150]
    TicketEvent.objects.filter(ticket=ticket, kind=TicketEvent.CREATED).update(author_name=sender_name, from_customer=True)
    TicketForm.objects.filter(pk=form.pk).update(
        received_count=form.received_count + 1, last_received_at=timezone.now(), last_error="",
    )
    # Ohne Nummer: an ihr laese eine oeffentliche Adresse ab, ob eine E-Mail zu einem Kunden gehoert.
    return {"created": True}


@hook_router.post("/{token}")
def hook(request, token: str):
    form = TicketForm.objects.filter(token=token).first()
    if form is None:
        raise HttpError(404, tr("Unbekannte Adresse."))
    if not form.secret and throttle.too_often(f"tickets-hook:{form.pk}:{throttle.client_ip(request)}",
                                              HOOK_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Einsendungen - bitte später noch einmal."))
    body = request.body
    if len(body) > webforms.MAX_BODY:
        failed(form, 413, tr("Die Einsendung ist zu gross."))
    if form.secret and not webforms.signature_ok(form.secret, body, request.headers.get("X-Webhook-Signature", "")):
        failed(form, 401, tr("Die Signatur passt nicht – stimmt das Geheimnis im Formular?"))
    try:
        payload = webforms.parse(body)
    except ValueError:
        failed(form, 400, tr("Die Einsendung ist kein JSON."))
    if not isinstance(payload, dict):
        failed(form, 400, tr("Die Einsendung ist kein JSON-Objekt."))
    try:
        return receive(form, payload)
    except ValueError as error:
        failed(form, 400, str(error))
