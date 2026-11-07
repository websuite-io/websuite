"""
`/api/crm` - eine Person anlegen (`POST /api/crm/people`: Organisation und Kontakt in einem Zug);
`GET /api/crm/lead-aliases/{id}` sagt, in welcher Organisation ein alter Lead aufging (`LeadAlias`,
seit CRM 0.9 gibt es keine Leads mehr) - fuer die Weiterleitung von `/crm/lead/<id>`.

Anrufe und Anrufarten bringt seit dem 22.10.2026 die Erweiterung `crm.anrufe` unter
`/api/crm/anrufe`.

NocoDB (Einstellungen, Abgleich, Webhook) bringt seit dem 21.10.2026 die Erweiterung `crm.nocodb`
unter `/api/crm/nocodb`.

Mehrere Unternehmen (CRM 0.8): `GET/PUT /api/crm/settings` - die Kundenkartei gemeinsam oder getrennt
(lesen jeder, aendern nur Admins); `GET /api/crm/organizations/{id}/states` und
`PUT …/states/{company_id}` - der Stand einer Organisation je Unternehmen, das das Konto sieht.
"""


from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database import companies, custom_fields
from core.backend.database.actor import acting_as
from core.backend.database.db_api import base_queryset
from core.backend.database.errors import DataRuleError
from core.backend.registry import TABLES

from . import states
from .phone import split_phone
from .models import STATUSES, Contact, LeadAlias, Organization
from .rollup import score
from core.backend.i18n import tr

router = Router(auth=django_auth)


@router.post("/people")
def create_person(request, body: dict = Body(...)):
    """
    Eine **Person** anlegen - Vorname, Nachname, Firma -, so wie die Daten in NocoDB aussehen: die
    Firma wird gefunden (gleicher Name) oder angelegt, die Person ihr Kontakt. Status, Quelle und
    zustaendig gehen an die Organisation (seit CRM 0.9, vorher an einen Lead): eine neue bekommt sie,
    eine gefundene nur, was ihr fehlt - und den Status nur, wenn er weiter ist als ihrer. Ohne
    Ansprechpartner wird die Person es. Die Notiz steht am Kontakt.

    Zusatzfelder (Core 1.3.4): `custom` fuer den Kontakt, `organization_custom` fuer die Firma -
    nur, wenn sie hier neu entsteht (eine gefundene bleibt, wie sie ist). Ein Weg des Teams, also
    gilt die Pflicht wie in `/api/db`; geprueft wird alles vor dem ersten Speichern.
    """
    first = str(body.get("first_name") or "").strip()
    last = str(body.get("last_name") or "").strip()
    company = str(body.get("company") or "").strip() or " ".join(p for p in (first, last) if p)
    if not (last or first):
        raise HttpError(400, tr("Vor- oder Nachname fehlt."))
    status = str(body.get("status") or "lead")
    if status not in dict(STATUSES):
        raise HttpError(400, tr("Unbekannter Status {status}.", status=repr(status)))
    phone = split_phone(str(body.get("phone") or "")) or {}
    if str(body.get("phone") or "").strip() and not phone:
        raise HttpError(400, tr("Telefonnummer nicht lesbar - bitte mit Vorwahl, z. B. +49 30 1234567 oder 030 1234567."))
    # Je Unternehmen (CRM 0.8): das gewaehlte, unter „Alle“ das des Formulars; gesucht wird die Firma
    # unter dem, was das Konto sieht - bei getrennter Kartei nur in diesem Unternehmen.
    owner = companies.creation_company(request.user, body.get("company_id") or None)
    found = base_queryset(TABLES["crm_organizations"], request.user)
    if not states.shared():
        found = found.filter(company=owner)
    org = found.filter(name__iexact=company).first()
    try:
        contact_custom = custom_fields.prepare("crm_contacts", body.get("custom"), request.user, creating=True)
        org_custom = custom_fields.prepare("crm_organizations", body.get("organization_custom"), request.user,
                                           creating=True) if org is None else {}
    except DataRuleError as exc:
        raise HttpError(400, str(exc))
    source = str(body.get("source") or "").strip()[:100]
    assigned = body.get("assigned_to_id") or None
    try:
        with transaction.atomic(), acting_as(request.user):
            new_org = org is None
            if new_org:
                org = Organization.objects.create(name=company[:200], user=request.user, company=owner)
                custom_fields.write(org.pk, org_custom)
            contact = Contact.objects.create(
                organization=org, user=request.user, first_name=first[:100], last_name=last[:100],
                role=str(body.get("role") or "").strip()[:100], email=str(body.get("email") or "").strip()[:254],
                linkedin_url=str(body.get("linkedin_url") or "").strip()[:300],
                notes=str(body.get("notes") or "").strip(), **phone,
            )
            custom_fields.write(contact.pk, contact_custom)
            # Der Stand im Unternehmen der Person - ueber denselben Weg wie die Oberflaeche (Pruefung von
            # zustaendig, Chronik, Webhook).
            target = str(owner.pk)
            current = states.state_of(org, target)
            wanted = {}
            if new_org or not current["status"] or score(status) > score(current["status"]):
                wanted["status"] = status
            if source and (new_org or not current["source"]):
                wanted["source"] = source
            if assigned and (new_org or not current["assigned_to_id"]):
                wanted["assigned_to_id"] = assigned
            if not current["contact_id"]:
                wanted["contact_id"] = contact.pk
            if wanted:
                states.write(org, target, wanted, author=request.user)
    except DataRuleError as exc:
        raise HttpError(400, str(exc))
    return {"organization_id": str(org.id), "contact_id": str(contact.id)}


@router.get("/lead-aliases/{lead_id}")
def lead_alias(request, lead_id: str):
    """
    Die Organisation zu einer alten Lead-Kennung (`LeadAlias`) - und ging sie spaeter in einer anderen
    auf, die, die blieb. Nur eine Organisation, die das Konto sieht; sonst 404.
    """
    from .merge import resolve

    try:
        found = LeadAlias.objects.filter(lead_id=lead_id).values_list("organization_id", flat=True).first()
        found = resolve(found) if found else None
    except (ValueError, ValidationError):
        found = None
    # Nur eine Organisation, die das Konto sieht (getrennte Kartei, CRM 0.8).
    if not found or not base_queryset(TABLES["crm_organizations"], request.user).filter(pk=found).exists():
        raise HttpError(404, tr("Diesen Lead gibt es nicht."))
    return {"organization_id": str(found)}


# --- Mehrere Unternehmen (CRM 0.8) ----------------------------------------------


@router.get("/settings")
def team_settings(request):
    """Was fuer das ganze Team gilt: die Kundenkartei gemeinsam (`shared`) oder getrennt (`separate`)."""
    return {"customer_file": states.mode()}


@router.put("/settings")
def put_team_settings(request, body: dict = Body(...)):
    """Nur Admins. Ein Schalter ohne Datenumbau (`states.py`) - zurueck geht es jederzeit."""
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Kundenkartei stellt nur ein Administrator ein."))
    try:
        return {"customer_file": states.set_mode(body.get("customer_file"))}
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


def visible_organization(request, organization_id) -> Organization:
    """Eine Organisation, die das Konto sieht - sonst 404, auch fuer die eines fremden Unternehmens."""
    try:
        org = base_queryset(TABLES["crm_organizations"], request.user).filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        org = None
    if org is None:
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return org


@router.get("/organizations/{organization_id}/states")
def organization_states(request, organization_id: str):
    """Der Stand je Unternehmen, das das Konto sieht - getrennt nur der des Eigentuemers."""
    return states.describe(visible_organization(request, organization_id), request.user)


@router.put("/organizations/{organization_id}/states/{company_id}")
def put_organization_state(request, organization_id: str, company_id: str, body: dict = Body(...)):
    """
    Den Stand in einem Unternehmen setzen - nur einem, das das Konto gerade sieht (sonst 404), bei
    getrennter Kartei nur dem Eigentuemer. Chronik und Webhook wie ueber `/api/db`.
    """
    org = visible_organization(request, organization_id)
    company = companies.check_company(request.user, company_id)
    if not states.shared() and company != str(org.company_id):
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    values = {name: body[name] for name in states.FIELDS if name in body and name != "last_contacted_at"}
    try:
        with transaction.atomic(), acting_as(request.user):
            states.write(org, company, values, author=request.user)
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error
    org.refresh_from_db()
    return states.describe(org, request.user)


# --- Dubletten (CRM 0.8) ---------------------------------------------------------------------------

#: So viele Zusammenfuehrungen je Stunde und Konto - ein Datenweg, mit Bremse.
MERGE_LIMIT = 120


def _writable_organizations(request, ids) -> list[Organization]:
    """Diese Organisationen, wenn das Konto sie alle sieht und aendern darf - sonst 404."""
    from core.backend.database.db_api import check_access

    table = TABLES["crm_organizations"]
    check_access(table, request.user, write=True)
    if not isinstance(ids, list) or not ids or len(ids) > 20 or len(set(map(str, ids))) != len(ids):
        raise HttpError(400, tr("Organisationen als Liste, jede einmal."))
    try:
        found = {str(o.pk): o for o in base_queryset(table, request.user, write=True).filter(pk__in=ids)}
    except (ValueError, ValidationError):
        found = {}
    if len(found) != len(set(map(str, ids))):
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return [found[str(i)] for i in ids]


#: Wie oft je Stunde und Konto nach Dubletten gefragt werden darf - die Seite fragt beim Oeffnen einer
#: Organisation und beim Anlegen, ein Programm soll damit nicht die ganze Kartei abtasten.
DUPLICATE_LIMIT = 600


def _duplicate_brake(request) -> None:
    from datetime import timedelta

    from core.backend.accounts import throttle

    if throttle.too_often(f"crm-duplicates:{request.user.pk}", DUPLICATE_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Anfragen in kurzer Zeit - bitte später noch einmal."))


@router.get("/duplicates")
def list_duplicates(request, organization_id: str = ""):
    """Moegliche Dubletten unter dem, was das Konto sieht - Paare mit Punktzahl und Grund (`duplicates.py`)."""
    from . import duplicates

    _duplicate_brake(request)
    if organization_id:
        visible_organization(request, organization_id)
    return {"items": duplicates.candidates(request.user, organization_id=organization_id or None),
            "threshold": duplicates.THRESHOLD}


@router.post("/duplicates/check")
def check_duplicates(request, body: dict = Body(...)):
    """Der Hinweis beim Anlegen: welche sichtbaren Organisationen zu Name, Website, E-Mail, Telefon passen."""
    from . import duplicates

    _duplicate_brake(request)
    values = {key: str(body.get(key) or "")[:300] for key in ("name", "website", "email", "contact_email")}
    phone = split_phone(str(body.get("phone") or "")) or {}
    for key in ("phone_country", "phone_area", "phone_number"):
        if body.get(key):
            phone[key] = str(body[key])[:20]
    values.update(phone)
    exclude = str(body.get("exclude") or "") or None
    return {"items": duplicates.check(request.user, values, exclude=exclude)}


@router.post("/duplicates/dismiss")
def dismiss_duplicate(request, body: dict = Body(...)):
    """„Keine Dublette“ - das Paar erscheint nicht mehr in der Liste."""
    from . import duplicates

    first, second = _writable_organizations(request, [body.get("first"), body.get("second")])
    if first.pk == second.pk:
        raise HttpError(400, tr("Eine Organisation lässt sich nicht mit sich selbst zusammenführen."))
    duplicates.dismiss(request.user, first.pk, second.pk)
    return {"ok": True}


#: Zusammenfuehren (CRM 0.8) - ein eigener Router unter `/crm/merge`, nur mit Sitzung (`session_only`):
#: endgueltig, also nie mit einem Schluessel, immer frisch angemeldet, auf der Demo fuer Demo-Konten zu.
merge_router = Router(auth=django_auth)


@merge_router.post("/preview")
def merge_preview(request, body: dict = Body(...)):
    """Was beim Zusammenfuehren uebernommen wird, was mitzieht, verloren ginge oder fehlt - schreibt nichts."""
    from . import merge

    target, *sources = _writable_organizations(request, [body.get("target_id"), *(body.get("source_ids") or [])])
    try:
        return merge.preview(target, sources, request.user)
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@merge_router.post("")
def merge_organizations(request, body: dict = Body(...)):
    """
    Zusammenfuehren - nur mit `confirm: true`, immer frisch angemeldet, gebremst. Geht dabei etwas verloren
    (`confirm_loss`) oder haben Beteiligte Zugaenge im Kunden-Portal (`confirm_portal`), je eine eigene
    Bestaetigung. Rueckgaengig gibt es nicht; die alten Kennungen fuehren zum Ziel (`OrganizationAlias`).
    """
    from datetime import timedelta

    from core.backend.accounts import throttle
    from core.backend.accounts.reauth import require_recent_login

    from . import merge

    if body.get("confirm") is not True:
        raise HttpError(400, tr("Zusammenführen bitte bestätigen."))
    require_recent_login(request)
    target, *sources = _writable_organizations(request, [body.get("target_id"), *(body.get("source_ids") or [])])
    choices = body.get("choices") or {}
    if not isinstance(choices, dict):
        raise HttpError(400, tr("Die Wahl je Feld ist ungültig."))
    if throttle.too_often(f"crm-merge:{request.user.pk}", MERGE_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Zusammenführungen in kurzer Zeit - bitte später noch einmal."))
    try:
        return merge.merge(target, sources, {str(k): str(v) for k, v in choices.items()}, request.user,
                           confirm_loss=body.get("confirm_loss") is True,
                           confirm_portal=body.get("confirm_portal") is True)
    except merge.MergeConflict as error:
        raise HttpError(409, str(error)) from error
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@router.get("/organizations/{organization_id}/resolve")
def resolve_organization(request, organization_id: str):
    """Wohin eine (alte) Kennung fuehrt - auch nach dem Zusammenfuehren; nur zu einer sichtbaren Organisation."""
    from .merge import resolve

    try:
        found = resolve(organization_id)
    except (ValueError, ValidationError):
        found = None
    if not found:
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    visible_organization(request, found)
    return {"organization_id": found}
