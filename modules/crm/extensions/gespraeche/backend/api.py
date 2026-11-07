"""
`/api/crm/gespraeche` - Gespraeche, ihre Dateien und die Vorlagen. Ist die Erweiterung (oder das CRM)
aus, antwortet die Tuer des Core mit 404 (`module_gate`).

- `GET /options` - die Arten, die Grenze je Datei und (mit `organization_id`) wohin Dateien gehen.
- `GET|POST /conversations`, `GET|PUT|DELETE /conversations/{id}` - Liste mit Filtern (Organisation,
  Art, Zeitraum, Teilnehmer, Suche in Notizen und Transkripten), anlegen, lesen, aendern, loeschen.
- `POST /conversations/{id}/files` - Dateien hochladen (multipart, Feld `files`).
- `GET /files/{id}` (`?download=true`), `GET /files/{id}/text`, `DELETE /files/{id}`.
- `GET|POST /templates`, `PUT|DELETE /templates/{id}`, `POST /templates/{id}/render`.

**Rechte** wie im CRM: wer die Organisation sieht, sieht und aendert ihre Gespraeche (je Unternehmen,
`conversations.py`). Loeschen nur, wer es angelegt hat, oder ein Administrator. Vorlagen verwalten nur
Administratoren - die fuer alle Unternehmen nur, wer zu allen gehoert. Die Einstellungen (Arten, Ablage,
Grenze) stehen in `settings_api.py` - nur mit Sitzung.

Ein Router ohne `session_only`: auf einer Demo schreiben Demo-Konten hier wie in `/api/db` (Daten).
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import formats, timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database import companies
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.platform.uploads import is_too_large
from modules.crm.public import organization_state

from . import conversations, files, options, storage, vorlagen
from .models import ConversationTemplate
from .webdav import NextcloudError

router = Router(auth=django_auth)


def _guard(call):
    try:
        return call()
    except conversations.NotFound as error:
        raise HttpError(404, str(error)) from error
    except conversations.Forbidden as error:
        raise HttpError(403, str(error)) from error
    except (DataRuleError, files.FileError) as error:
        raise HttpError(400, str(error)) from error
    except NextcloudError as error:
        raise HttpError(502, str(error)) from error


@router.get("/options")
def get_options(request, organization_id: str = ""):
    current = options.current()
    out = {"kinds": current["kinds"], "max_mb": current["max_mb"], "storage": current["storage"],
           "extensions": sorted(files.ALLOWED), "placeholders": list(vorlagen.PLACEHOLDERS)}
    if organization_id:
        org = _guard(lambda: conversations.organization(request.user, organization_id))
        where = storage.target(org.pk)
        out["target"] = {"storage": where["storage"], "path": where.get("path", "")}
    return out


@router.get("/conversations")
def list_conversations(request):
    rows, total = _guard(lambda: conversations.search(request.user, request.GET))
    return {"total": total, "items": conversations.out(rows, str(request.GET.get("q") or "").strip())}


@router.post("/conversations")
def create_conversation(request, body: dict = Body(...)):
    conversation, status = _guard(lambda: conversations.create(request.user, body))
    return {**conversations.out([conversation], detail=True)[0], "status_set": status}


@router.get("/conversations/{conversation_id}")
def get_conversation(request, conversation_id: str):
    conversation = _guard(lambda: conversations.get(request.user, conversation_id))
    return conversations.out([conversation], detail=True)[0]


@router.put("/conversations/{conversation_id}")
def update_conversation(request, conversation_id: str, body: dict = Body(...)):
    def run():
        found = conversations.get(request.user, conversation_id)
        return conversations.update(request.user, found, body)

    conversation, status = _guard(run)
    return {**conversations.out([conversation], detail=True)[0], "status_set": status}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(request, conversation_id: str):
    _guard(lambda: conversations.delete(request.user, conversations.get(request.user, conversation_id)))
    return {"ok": True}


@router.post("/conversations/{conversation_id}/files")
def upload(request, conversation_id: str):
    """
    Dateien ans Gespraech. Zu grosse Anfragen scheitern an ihrer Laenge, **bevor** Django sie liest -
    deshalb liest der Endpunkt `request.FILES` selbst (ein `File`-Parameter liesse ninja vorher alles
    empfangen).
    """
    conversation = _guard(lambda: conversations.get(request.user, conversation_id))
    limit = options.max_bytes()
    # Die Grenze der Anfrage aus den Dateien, die noch passen - hoechstens `MAX_PER_REQUEST`.
    remaining = files.MAX_FILES - conversation.files.count()
    if remaining <= 0:
        raise HttpError(400, tr("Höchstens {max} Dateien je Gespräch.", max=files.MAX_FILES))
    if is_too_large(request, limit * min(remaining, files.MAX_PER_REQUEST)):
        raise HttpError(413, tr("Zu gross (höchstens {mb} MB je Datei).", mb=limit // (1024 * 1024)))
    uploads = request.FILES.getlist("files")
    if not uploads:
        raise HttpError(400, tr("Keine Datei."))
    if len(uploads) > files.MAX_PER_REQUEST:
        raise HttpError(400, tr("Höchstens {max} Dateien auf einmal.", max=files.MAX_PER_REQUEST))
    stored = _guard(lambda: storage.store(conversation, uploads, request.user))
    return [conversations.file_out(record) for record in stored]


@router.get("/files/{file_id}")
def download(request, file_id: str, download: bool = False):
    record = _guard(lambda: conversations.get_file(request.user, file_id))
    return _guard(lambda: storage.serve(record, request, download=download))


@router.get("/files/{file_id}/text")
def file_text(request, file_id: str):
    record = _guard(lambda: conversations.get_file(request.user, file_id))
    return {"id": str(record.id), "name": record.name, "text": record.text}


@router.delete("/files/{file_id}")
def delete_file(request, file_id: str):
    record = _guard(lambda: conversations.get_file(request.user, file_id))
    if not conversations.may_delete(request.user, record):
        raise HttpError(403, tr("Löschen darf nur, wer es angelegt hat, oder ein Administrator."))
    record.delete()
    return {"ok": True}


# --- Vorlagen -----------------------------------------------------------------------------------


@router.get("/templates")
def list_templates(request, kind: str = ""):
    found = vorlagen.visible(request.user)
    if kind:
        found = found.filter(kind__in=[kind, ""])
    return [vorlagen.out(t) for t in found.order_by("kind", "position", "name")]


def _template(request, template_id) -> ConversationTemplate:
    try:
        found = vorlagen.visible(request.user).filter(pk=template_id).first()
    except (ValueError, TypeError, ValidationError):  # keine UUID: wie eine unbekannte Vorlage
        found = None
    if found is None:
        raise HttpError(404, tr("Diese Vorlage gibt es nicht."))
    return found


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Vorlagen verwaltet nur ein Administrator."))


def _manage(request, company_value) -> str | None:
    """Nur Administratoren; die fuer alle nur, wer zu allen Unternehmen gehoert (sonst 403), fremde 404."""
    _staff(request)
    return companies.settings_company(request.user, company_value, write=True)


def _apply_template(template: ConversationTemplate, body: dict) -> None:
    if "name" in body:
        name = str(body.get("name") or "").strip()[:120]
        if not name:
            raise HttpError(400, tr("Der Name fehlt."))
        template.name = name
    if "body" in body:
        template.body = str(body.get("body") or "")[:vorlagen.MAX_BODY]
    if "kind" in body:
        kind = str(body.get("kind") or "")
        if kind and options.kind(kind) is None:
            raise HttpError(400, tr("Unbekannte Art {kind}.", kind=repr(kind)))
        template.kind = kind
    if "position" in body:
        try:
            template.position = max(0, int(body.get("position") or 0))
        except (TypeError, ValueError):
            raise HttpError(400, tr("Die Position ist keine Zahl.")) from None
    if "is_default" in body:
        template.is_default = body.get("is_default") is True


@router.post("/templates")
def create_template(request, body: dict = Body(...)):
    company = _manage(request, body.get("company_id"))
    template = ConversationTemplate(user=request.user, company_id=company, name="")
    _apply_template(template, {"name": "", **body})
    last = ConversationTemplate.objects.filter(kind=template.kind).order_by("-position").first()
    if "position" not in body:
        template.position = (last.position + 1) if last else 0
    with transaction.atomic():
        template.save()
        if template.is_default:
            vorlagen.make_default(template)
    return vorlagen.out(template)


@router.put("/templates/{template_id}")
def update_template(request, template_id: str, body: dict = Body(...)):
    _staff(request)
    template = _template(request, template_id)
    _manage(request, str(template.company_id) if template.company_id else None)
    _apply_template(template, body)
    with transaction.atomic():
        template.save()
        if template.is_default:
            vorlagen.make_default(template)
    return vorlagen.out(template)


@router.delete("/templates/{template_id}")
def delete_template(request, template_id: str):
    _staff(request)
    template = _template(request, template_id)
    _manage(request, str(template.company_id) if template.company_id else None)
    template.delete()
    return {"ok": True}


@router.post("/templates/{template_id}/render")
def render_template(request, template_id: str, body: dict = Body(...)):
    """Die Vorlage mit den Werten des Gespraechs, das gerade angelegt wird - nur fuer sichtbare Organisationen."""
    template = _template(request, template_id)
    org = _guard(lambda: conversations.organization(request.user, body.get("organization_id")))
    values = _guard(lambda: vorlagen_values(request.user, org, body))
    return {"text": vorlagen.render(template.body, values)}


def vorlagen_values(user, org, body: dict) -> dict:
    """Was die Platzhalter einer Vorlage einsetzen - nur aus Daten, die das Konto ohnehin sieht."""
    when = conversations.moment(body.get("occurred_at"))
    contacts = conversations.clean_contacts(org, body.get("contact_ids")) if body.get("contact_ids") else []
    people = conversations.clean_participants(body.get("participant_ids")) if body.get("participant_ids") else []
    names = conversations._contacts(contacts)
    state = organization_state(org.pk) or {}
    partner = conversations._contacts([state["contact_id"]]) if state.get("contact_id") else {}
    team = conversations._people([user.pk, *people])
    kind = options.kind(str(body.get("kind") or "")) or {}
    local = timezone.localtime(when)
    return {
        "organisation": org.name,
        "ansprechpartner": next(iter(partner.values()), {}).get("name", "") or
                           (names[contacts[0]]["name"] if contacts else ""),
        "kontakte": ", ".join(names[pk]["name"] for pk in contacts if pk in names),
        "datum": formats.date_format(local, "d.m.Y"),
        "uhrzeit": formats.time_format(local, "H:i"),
        "art": kind.get("label", ""),
        "ich": team.get(user.pk, ""),
        "teilnehmer": ", ".join(team[pk] for pk in [user.pk, *people] if pk in team),
    }
