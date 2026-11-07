"""
`/api/crm/anrufe` - Anrufe und Anrufarten (seit CRM 0.4, als Erweiterung seit dem 22.10.2026).

Ein Anruf schreibt in die Chronik des CRM (`Activity`) und setzt, wenn das Ergebnis es sagt,
den Status der Organisation (seit CRM 0.9 gibt es keine Leads mehr).
Die Modelle kommen aus `modules.crm.public`.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database.actor import acting_as
from modules.crm.public import (
    ORGANIZATION_STATUSES, Activity, CallType, Contact, organization_state, set_organization_status, state_company,
    visible_organizations,
)

from . import calls
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


def call_type_info(call_type: CallType) -> dict:
    return {"id": str(call_type.id), "name": call_type.name, "position": call_type.position,
            "outcome_status": call_type.outcome_status}


def checked_outcome_status(value) -> dict:
    if not isinstance(value, dict):
        raise HttpError(400, tr("'outcome_status' muss ein Objekt sein."))
    statuses = dict(ORGANIZATION_STATUSES)
    wrong = [v for v in value.values() if v and v not in statuses]
    if wrong:
        raise HttpError(400, tr("Unbekannter Status: {value}", value=', '.join(map(str, wrong))))
    return {str(k): v for k, v in value.items() if v}


@router.post("/call-types")
def create_call_type(request, body: dict = Body(...)):
    require_admin(request)
    name = str(body.get("name") or "").strip()
    if not name:
        raise HttpError(400, tr("Der Name fehlt."))
    last = CallType.objects.order_by("-position").first()
    call_type = CallType.objects.create(
        name=name[:100], position=(last.position + 1) if last else 0, user=request.user,
        outcome_status=checked_outcome_status(body.get("outcome_status") or dict(calls.DEFAULT_TYPES[0][1])),
    )
    return call_type_info(call_type)


@router.put("/call-types/{type_id}")
def update_call_type(request, type_id: str, body: dict = Body(...)):
    require_admin(request)
    call_type = CallType.objects.filter(pk=type_id).first()
    if call_type is None:
        raise HttpError(404, tr("Diesen Anruftyp gibt es nicht."))
    if "name" in body:
        name = str(body["name"] or "").strip()
        if not name:
            raise HttpError(400, tr("Der Name fehlt."))
        call_type.name = name[:100]
    if "position" in body:
        call_type.position = max(0, int(body["position"] or 0))
    if "outcome_status" in body:
        call_type.outcome_status = checked_outcome_status(body["outcome_status"])
    call_type.save()
    return call_type_info(call_type)


@router.delete("/call-types/{type_id}")
def delete_call_type(request, type_id: str):
    """Fruehere Anrufe behalten den Namen (`call_type_name`)."""
    require_admin(request)
    CallType.objects.filter(pk=type_id).delete()
    return {"ok": True}


@router.post("/calls")
def save_call(request, body: dict = Body(...)):
    """
    Ein Anruf aus der Anrufansicht - in einem Zug: Eintrag in der Chronik und, wenn
    das Ergebnis es sagt, der neue Status. Der Status kommt aus dem Ergebnis im
    Skript (`calls.status_for`), es sei denn, die Ansicht schickt ausdruecklich einen.

    Angerufen wird eine Organisation (`organization_id`), auf Wunsch eine bestimmte Person darin
    (`contact_id`, sonst ihr Ansprechpartner); der Status steht an ihr - im Unternehmen, in dem angerufen
    wird (CRM 0.8). Seit CRM 0.9 ohne `lead_id`.
    """
    # Nur, was das Konto sieht (CRM 0.8: getrennte Kartei - fremde Unternehmen gibt es nicht).
    if not body.get("organization_id"):
        raise HttpError(400, tr("Wen angerufen wurde, fehlt."))
    try:
        org = visible_organizations(request.user).filter(pk=body.get("organization_id")).first()
    except (ValueError, ValidationError):
        org = None
    if org is None:
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    company = state_company(org.pk, request.user)
    state = organization_state(org.pk, company)
    before = state["status"] or "lead"
    contact_id = state["contact_id"]
    if body.get("contact_id"):
        try:
            found = Contact.objects.filter(pk=body.get("contact_id"), organization_id=org.pk).values_list(
                "pk", flat=True).first()
        except (ValueError, ValidationError):
            found = None
        if found is None:
            raise HttpError(404, tr("Diesen Kontakt gibt es nicht."))
        contact_id = found
    call_type = CallType.objects.filter(pk=body.get("call_type_id")).first() if body.get("call_type_id") else None
    reached = bool(body.get("reached"))
    reason = str(body.get("not_reached_reason") or "")
    if not reached and reason and reason not in calls.NOT_REACHED:
        raise HttpError(400, tr("Unbekannter Grund {reason}.", reason=repr(reason)))
    outcomes = [str(o) for o in body.get("outcomes") or [] if o] if reached else []
    status = body.get("status") or (calls.status_for(call_type, outcomes) if reached else None)
    if status and status not in dict(ORGANIZATION_STATUSES):
        raise HttpError(400, tr("Unbekannter Status {status}.", status=repr(status)))
    occurred = parse_datetime(str(body.get("occurred_at") or "")) or timezone.now()
    from modules.scripts.public import visible_script_title

    script_title = visible_script_title(request.user, body.get("script_id"))
    script_id = body.get("script_id") if script_title is not None else None

    with transaction.atomic(), acting_as(request.user):
        activity = Activity.objects.create(
            user=request.user,
            organization_id=org.pk, contact_id=contact_id,
            kind=Activity.CALL, occurred_at=occurred, reached=reached,
            appointment=calls.appointment_in(outcomes) if reached else None,
            duration_seconds=max(0, int(body.get("duration_seconds") or 0)),
            call_type=call_type, call_type_name=call_type.name if call_type else "",
            not_reached_reason="" if reached else reason,
            # Seit CRM 0.8 ohne Fremdschluessel: nur ein Skript, das das Konto sieht (`scripts/public`).
            outcomes=outcomes, script_id=script_id,
            script_title=(script_title or str(body.get("script_title") or ""))[:200],
            path=body.get("path") or [], answers=body.get("answers") or [],
            status_from=before, status_to=status or before,
            # Gespeichert, nicht angezeigt (die Chronik beschreibt Anrufe selbst) - bleibt deutsch.
            summary="Gespräch" if reached else "Nicht erreicht",
            notes=str(body.get("notes") or "").strip(),
        )
        if status and status != before:
            set_organization_status(org.pk, status, company=company)
    return {"activity_id": str(activity.id), "status_from": activity.status_from, "status_to": status or before,
            "appointment": activity.appointment}
