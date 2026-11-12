"""
`/api/kampagnen` - Formulare verwalten (nur Administratoren) und der Webhook fuer OpnForm.

- `GET /api/kampagnen/overview?days=30&by=campaign|source` - Besucher, Leads, Termine, Kunden.
- `GET/POST /api/kampagnen/forms`, `PATCH/DELETE …/forms/{id}`, `POST …/forms/{id}/token` (neuer
  Schluessel). Der Schluessel steht in der Adresse des Webhooks; deshalb nicht ueber `/api/db`.
- `POST /api/kampagnen/hook/{token}` - **oeffentlich, ohne CSRF** (`webhook=True`): OpnForm
  liefert eine Einsendung, daraus wird eine Anfrage an einer Organisation im CRM
  (`modules/crm/public/organization_from_form`) mit Herkunft.

Je Unternehmen (Core 1.3.5, Stufe 3): ein Formular gehoert einem Unternehmen (`company_id` beim
Anlegen, sonst das gewaehlte); Organisation und Herkunft seiner Einsendungen landen dort. Formulare und
Uebersicht zeigen nur die Unternehmen, die das Konto gerade sieht.
"""


from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database import companies
from core.backend.registry.rights import require_right
from modules.crm.public import organization_from_form, set_organization_attributes

from . import opnform, overview
from .models import CLICK_FIELDS, OTHER_PARAMETERS, UTM_FIELDS, Attribution, FormHook, new_token
from core.backend.i18n import tr

router = Router(auth=django_auth)
hook_router = Router(auth=None)

MAX_BODY = 512 * 1024
#: Einsendungen je Formular in der Stunde - auch signiert, denn OpnForm signiert, was jeder Besucher einsendet. Ein
#: oeffentliches Formular loest sonst beliebig viele Leads aus (und Mails, die Regeln der Automationen daran haengen).
HOOK_LIMIT_PER_FORM = 300
#: Ohne Geheimnis zusaetzlich je Formular und Adresse (wie die Formulare der Tickets).
HOOK_LIMIT_PER_ADDRESS = 30


def first_touch(found: dict) -> dict:
    """Was vom ersten Kontakt an der Organisation steht - Spalten der Liste im CRM (`listFields`)."""
    return {name: found.get(name, "") for name in ("utm_source", "utm_medium", "utm_campaign")}


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Formulare verwaltet nur ein Administrator."))


def form_out(form: FormHook, request) -> dict:
    return {
        "id": str(form.id), "name": form.name, "lead_source": form.lead_source, "mapping": form.mapping,
        "has_secret": bool(form.secret), "received_count": form.received_count,
        "last_received_at": form.last_received_at.isoformat() if form.last_received_at else None,
        "last_error": form.last_error, "created_at": form.created_at.isoformat(),
        "webhook_url": request.build_absolute_uri(f"/api/kampagnen/hook/{form.token}"),
        "company_id": str(form.company_id), "company_name": form.company.name,
    }


def apply(form: FormHook, body: dict) -> None:
    if "name" in body:
        form.name = str(body.get("name") or "").strip()[:200]
        if not form.name:
            raise HttpError(400, tr("Das Formular braucht einen Namen."))
    if "lead_source" in body:
        form.lead_source = str(body.get("lead_source") or "").strip()[:100]
    if "secret" in body and body["secret"] is not None:
        form.secret = str(body["secret"]).strip()[:200]
    if "mapping" in body:
        mapping = body.get("mapping") or {}
        if not isinstance(mapping, dict):
            raise HttpError(400, tr("'mapping' muss Rolle → Feldname sein."))
        form.mapping = {role: str(name)[:200] for role, name in mapping.items() if role in opnform.ROLES and name}


@router.get("/overview")
def campaign_overview(request, days: int = 30, by: str = "campaign"):
    """Je Kampagne oder Quelle: Besucher, Leads, Termine, Kunden und die Quoten dazwischen."""
    require_right(request.user, "kampagnen.analytics")
    return overview.build(days, by, companies=companies.visible_ids(request.user))


def visible_forms(request):
    """Die Formulare der Unternehmen, die das Konto gerade sieht."""
    return FormHook.objects.filter(company_id__in=companies.visible_ids(request.user)).select_related("company")


@router.get("/forms")
def list_forms(request):
    require_admin(request)
    return {"forms": [form_out(f, request) for f in visible_forms(request)], "roles": list(opnform.ROLES)}


@router.post("/forms")
def create_form(request, body: dict = Body(...)):
    require_admin(request)
    # Je Unternehmen: das gewaehlte, unter „Alle“ das im Formular (`company_id`) - ein fremdes gibt es nicht.
    company = companies.creation_company(request.user, body.get("company_id") or None)
    form = FormHook(user=request.user, name="", company=company)
    apply(form, {"name": "", **body})
    form.save()
    return form_out(form, request)


def get_form(request, form_id: str) -> FormHook:
    try:
        form = visible_forms(request).filter(pk=form_id).first()
    except (ValueError, ValidationError):
        form = None
    if form is None:
        raise HttpError(404, tr("Dieses Formular gibt es nicht."))
    return form


@router.patch("/forms/{form_id}")
def update_form(request, form_id: str, body: dict = Body(...)):
    require_admin(request)
    form = get_form(request, form_id)
    apply(form, body)
    form.save()
    return form_out(form, request)


@router.post("/forms/{form_id}/token")
def rotate_token(request, form_id: str):
    """Ein neuer Schluessel - die alte Adresse nimmt nichts mehr an."""
    require_admin(request)
    form = get_form(request, form_id)
    form.token = new_token()
    form.save(update_fields=["token", "updated_at"])
    return form_out(form, request)


@router.delete("/forms/{form_id}")
def delete_form(request, form_id: str):
    require_admin(request)
    get_form(request, form_id).delete()
    return {"deleted": True}


# --- Webhook ------------------------------------------------------------------


def actor(form: FormHook):
    """Wer im CRM als „angelegt von“ steht: wer das Formular angelegt hat, sonst ein Admin."""
    if form.user_id and form.user.is_active:
        return form.user
    return get_user_model().objects.filter(is_staff=True, is_active=True).order_by("pk").first()


def failed(form: FormHook, status: int, message: str):
    FormHook.objects.filter(pk=form.pk).update(last_error=message[:300])
    raise HttpError(status, message)


def receive(form: FormHook, payload: dict) -> dict:
    values = opnform.fields(payload)
    found = opnform.attribution(payload, values)
    person = opnform.roles(values, form.mapping)
    source = found.get("utm_source") or form.lead_source or form.name
    with transaction.atomic():
        result = organization_from_form(
            user=actor(form), first_name=person["first_name"], last_name=person["last_name"],
            company=person["company"], email=person["email"], phone=person["phone"], role=person["role"],
            message=person["message"], source=source, note_title=f"Formular „{form.name}“",
            company_id=form.company_id,
        )
        attribution = Attribution.objects.create(
            organization_id=result["organization_id"], contact_id=result["contact_id"] or None, form=form,
            form_name=form.name, user=form.user,
            company_id=form.company_id,
            **{name: found.get(name, "") for name in (*UTM_FIELDS, *CLICK_FIELDS)},
            click_ids={name: found[name] for name in OTHER_PARAMETERS if name in found},
            visitor_id=person["visitor_id"][:100], landing_page=person["landing_page"][:500],
            new_lead=result["created"], fields=values,
        )
        if not Attribution.objects.filter(organization_id=result["organization_id"]).exclude(pk=attribution.pk).exists():
            # Der erste Kontakt steht an der Organisation - die Liste des CRM filtert danach (`module.ts`).
            # Hat sie schon eine Herkunft, bleibt deren (seit CRM 0.9 ohne Lead, vorher am Lead und `merged`).
            set_organization_attributes(result["organization_id"], "kampagnen", first_touch(found))
        FormHook.objects.filter(pk=form.pk).update(
            received_count=form.received_count + 1, last_received_at=timezone.now(), last_error="",
        )
    return {"organization_id": result["organization_id"], "contact_id": result["contact_id"], "created": result["created"],
            "attribution_id": str(attribution.id)}


@hook_router.post("/{token}")
def hook(request, token: str):
    from datetime import timedelta

    from core.backend.accounts import throttle

    form = FormHook.objects.filter(token=token).first()
    if form is None:
        raise HttpError(404, tr("Unbekannte Adresse."))
    if (throttle.too_often(f"kampagnen-hook:{form.pk}", HOOK_LIMIT_PER_FORM, timedelta(hours=1))
            or (not form.secret and throttle.too_often(f"kampagnen-hook:{form.pk}:{throttle.client_ip(request)}",
                                                       HOOK_LIMIT_PER_ADDRESS, timedelta(hours=1)))):
        raise HttpError(429, tr("Zu viele Einsendungen - bitte später noch einmal."))
    body = request.body
    if len(body) > MAX_BODY:
        failed(form, 413, tr("Die Einsendung ist zu gross."))
    if form.secret and not opnform.signature_ok(form.secret, body, request.headers.get("X-Webhook-Signature", "")):
        failed(form, 401, tr("Die Signatur passt nicht – stimmt das Geheimnis in OpnForm?"))
    try:
        payload = opnform.parse(body)
    except ValueError:
        failed(form, 400, tr("Die Einsendung ist kein JSON."))
    if not isinstance(payload, dict):
        failed(form, 400, tr("Die Einsendung ist kein JSON-Objekt."))
    try:
        receive(form, payload)
    except ValueError as error:
        failed(form, 400, str(error))
    # Keine Kennungen in der Antwort: wer die Adresse kennt, erfuehre sonst, ob eine Adresse schon Kunde ist.
    return {"ok": True}
