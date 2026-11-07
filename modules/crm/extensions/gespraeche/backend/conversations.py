"""
Gespraeche lesen und schreiben - eine Stelle fuer API und MCP, damit beide gleich pruefen.

**Wer sieht was.** Ein Gespraech sieht, wer seine Organisation sieht (`crm/public.visible_organizations`,
getrennte Kundenkartei: nur die eigenen) **und** sein Unternehmen gerade sieht - wie die Chronik.
Aendern darf es jeder, der es sieht (die Daten des CRM gehoeren dem Team); loeschen nur, wer es
angelegt hat, oder ein Administrator. Dateien ebenso.

**Chronik.** Beim Anlegen schreibt das Gespraech eine Notiz in die Chronik der Organisation
(„Gespräch: Closing“ mit Ergebnis und naechstem Schritt), beim Aendern wird sie nachgefuehrt, beim
Loeschen geht sie mit.

**Status.** Hat die Art einen vorgeschlagenen Status (nach dem Closing „Kunde“), setzt das Speichern
ihn nur mit `set_status: true` - die Oberflaeche fragt vorher.
"""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from modules.crm.public import (
    Activity, Contact, customer_file_shared, set_organization_status, state_company, visible_organizations,
)

from . import options
from .models import Conversation, ConversationFile

LIST_LIMIT = 200
SCAN_LIMIT = 2000


class NotFound(LookupError):
    """Gibt es nicht - oder das Konto sieht es nicht; dieselbe Antwort fuer beides."""


class Forbidden(PermissionError):
    pass


# --- Grenzen ------------------------------------------------------------------------------------


def company_filter(queryset, ids):
    """`Table.company_filter` der Gespraeche: die der Unternehmen `ids`, getrennt nur an eigenen Organisationen."""
    queryset = queryset.filter(company_id__in=ids)
    return queryset if customer_file_shared() else queryset.filter(organization__company_id__in=ids)


def file_company_filter(queryset, ids):
    queryset = queryset.filter(company_id__in=ids)
    return queryset if customer_file_shared() else queryset.filter(conversation__organization__company_id__in=ids)


def visible(user):
    return Conversation.objects.filter(
        company_id__in=companies.visible_ids(user), organization__in=visible_organizations(user),
    ).select_related("organization")


def get(user, conversation_id) -> Conversation:
    try:
        found = visible(user).filter(pk=conversation_id).first()
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise NotFound(tr("Dieses Gespräch gibt es nicht."))
    return found


def get_file(user, file_id) -> ConversationFile:
    try:
        found = ConversationFile.objects.filter(pk=file_id, conversation__in=visible(user)).select_related(
            "conversation").first()
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise NotFound(tr("Diese Datei gibt es nicht."))
    return found


def may_delete(user, row) -> bool:
    return bool(user.is_staff or (row.user_id and row.user_id == user.pk))


def organization(user, organization_id):
    try:
        found = visible_organizations(user).filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise NotFound(tr("Diese Organisation gibt es nicht."))
    return found


# --- Werte pruefen ------------------------------------------------------------------------------


def _text(body: dict, name: str, limit: int) -> str:
    value = body.get(name)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise DataRuleError(tr("{name} muss Text sein.", name=name))
    return value.strip()[:limit]


def clean_link(value: str) -> str:
    """Nur `http(s)://…` - ein `javascript:` hat in einem Link zum Termin nichts verloren."""
    if not value:
        return ""
    parts = urlsplit(value)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or any(c.isspace() for c in value):
        raise DataRuleError(tr("Der Link muss mit http:// oder https:// beginnen."))
    return value


def moment(value):
    if value in (None, ""):
        return timezone.now()
    parsed = parse_datetime(str(value))
    if parsed is None:
        raise DataRuleError(tr("Datum und Uhrzeit sind nicht lesbar."))
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed)
    return parsed


def minutes(value):
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise DataRuleError(tr("Die Dauer ist keine Zahl.")) from None
    if not 0 <= number <= 24 * 60:
        raise DataRuleError(tr("Die Dauer liegt zwischen 0 und 1440 Minuten."))
    return number


def ids(value) -> list[str]:
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise DataRuleError(tr("Eine Liste erwartet."))
    return [str(v) for v in value if v not in (None, "")][:50]


def team():
    return get_user_model().objects.filter(is_active=True, portal_account__isnull=True)


def clean_contacts(org, value) -> list[str]:
    wanted = ids(value)
    if not wanted:
        return []
    try:
        found = {str(pk) for pk in Contact.objects.filter(organization=org, pk__in=wanted).values_list("pk", flat=True)}
    except (ValueError, ValidationError):
        found = set()
    if len(found) != len(set(wanted)):
        raise DataRuleError(tr("Ein Kontakt gehört nicht zu dieser Organisation."))
    return [w for w in dict.fromkeys(wanted)]


def clean_participants(value) -> list[int]:
    wanted = []
    for v in ids(value):
        try:
            wanted.append(int(v))
        except ValueError:
            raise DataRuleError(tr("Unbekannter Teilnehmer.")) from None
    wanted = list(dict.fromkeys(wanted))
    if len(set(team().filter(pk__in=wanted).values_list("pk", flat=True))) != len(wanted):
        raise DataRuleError(tr("Unbekannter Teilnehmer."))
    return wanted


def clean_kind(value, current: str | None = None) -> dict:
    key = str(value or "").strip()
    found = options.kind(key)
    if found is None or (not found["enabled"] and key != current):
        raise DataRuleError(tr("Unbekannte Art {kind}.", kind=repr(key)))
    return found


# --- Chronik ------------------------------------------------------------------------------------


def chronicle_text(conversation: Conversation) -> str:
    """Was in der Chronik unter „Gespräch: …“ steht - Ergebnis und naechster Schritt, sonst der Anfang der Notizen."""
    lines = []
    if conversation.outcome:
        lines.append(f"Ergebnis: {conversation.outcome}")
    if conversation.next_step:
        lines.append(f"Nächster Schritt: {conversation.next_step}")
    if not lines and conversation.notes:
        text = conversation.notes.strip()
        lines.append(text[:300] + ("…" if len(text) > 300 else ""))
    return "\n".join(lines)


def write_chronicle(conversation: Conversation, user) -> None:
    summary = f"Gespräch: {conversation.kind_label or conversation.kind}"[:300]
    contact = conversation.contact_ids[0] if conversation.contact_ids else None
    activity = Activity.objects.filter(pk=conversation.activity_id).first() if conversation.activity_id else None
    if activity is None:
        activity = Activity.objects.create(
            organization_id=conversation.organization_id, contact_id=contact, kind=Activity.NOTE,
            occurred_at=conversation.occurred_at, summary=summary, notes=chronicle_text(conversation), user=user,
            company_id=conversation.company_id,
        )
        Conversation.objects.filter(pk=conversation.pk).update(activity=activity)
        conversation.activity = activity
        return
    activity.summary, activity.notes, activity.occurred_at = summary, chronicle_text(conversation), conversation.occurred_at
    activity.contact_id = contact
    activity.save(update_fields=["summary", "notes", "occurred_at", "contact", "updated_at"])


# --- Schreiben ----------------------------------------------------------------------------------


def apply(conversation: Conversation, body: dict, org, *, creating: bool) -> None:
    if creating or "kind" in body:
        kind = clean_kind(body.get("kind"), None if creating else conversation.kind)
        conversation.kind, conversation.kind_label = kind["key"], kind["label"]
    if creating or "occurred_at" in body:
        conversation.occurred_at = moment(body.get("occurred_at"))
    if "duration_minutes" in body:
        conversation.duration_minutes = minutes(body.get("duration_minutes"))
    for name, limit in (("location", 200), ("notes", 200_000), ("outcome", 500), ("next_step", 500)):
        if name in body:
            setattr(conversation, name, _text(body, name, limit))
    if "link" in body:
        conversation.link = clean_link(_text(body, "link", 500))
    if "contact_ids" in body:
        conversation.contact_ids = clean_contacts(org, body.get("contact_ids"))
    if "participant_ids" in body:
        conversation.participant_ids = clean_participants(body.get("participant_ids"))


def suggest(conversation: Conversation, body: dict) -> str:
    """Den vorgeschlagenen Status setzen, wenn bestaetigt - der neue Status oder leer."""
    if body.get("set_status") is not True:
        return ""
    kind = options.kind(conversation.kind) or {}
    status = kind.get("suggest_status") or ""
    if status and set_organization_status(conversation.organization_id, status, company=conversation.company_id):
        return status
    return ""


def create(user, body: dict) -> tuple[Conversation, str]:
    org = organization(user, body.get("organization_id"))
    conversation = Conversation(organization=org, user=user, company_id=state_company(org.pk, user))
    apply(conversation, body, org, creating=True)
    with transaction.atomic(), acting_as(user):
        conversation.save()
        write_chronicle(conversation, user)
        status = suggest(conversation, body)
    return conversation, status


def update(user, conversation: Conversation, body: dict) -> tuple[Conversation, str]:
    apply(conversation, body, conversation.organization, creating=False)
    with transaction.atomic(), acting_as(user):
        conversation.save()
        write_chronicle(conversation, user)
        status = suggest(conversation, body)
    return conversation, status


def delete(user, conversation: Conversation) -> None:
    if not may_delete(user, conversation):
        raise Forbidden(tr("Löschen darf nur, wer es angelegt hat, oder ein Administrator."))
    with transaction.atomic(), acting_as(user):
        activity = conversation.activity_id
        conversation.delete()
        if activity:
            Activity.objects.filter(pk=activity).delete()


# --- Lesen --------------------------------------------------------------------------------------


def _people(pks) -> dict:
    rows = get_user_model().objects.filter(pk__in=set(pks)).values("pk", "username", "first_name", "last_name")
    return {r["pk"]: (" ".join(p for p in (r["first_name"], r["last_name"]) if p) or r["username"]) for r in rows}


def _contacts(pks) -> dict:
    try:
        rows = Contact.objects.filter(pk__in=set(pks)).values("pk", "first_name", "last_name", "role")
    except (ValueError, ValidationError):
        return {}
    return {str(r["pk"]): {"name": " ".join(p for p in (r["first_name"], r["last_name"]) if p), "role": r["role"]}
            for r in rows}


def file_url(record: ConversationFile) -> str:
    return f"/api/crm/gespraeche/files/{record.id}"


def file_out(record: ConversationFile) -> dict:
    return {"id": str(record.id), "name": record.name, "size": record.size, "content_type": record.content_type,
            "kind": record.kind, "storage": record.storage, "url": file_url(record),
            "nextcloud_url": record.nextcloud_url, "has_text": bool(record.text), "text_length": len(record.text),
            "created_at": record.created_at.isoformat(), "user_id": record.user_id}


def snippet(text: str, query: str, width: int = 70) -> str:
    if not text:
        return ""
    lower = text.lower()
    at = lower.find(query.lower()) if query else -1
    if at < 0:
        flat = " ".join(text.split())
        return flat[: width * 2] + ("…" if len(flat) > width * 2 else "")
    start, end = max(0, at - width), min(len(text), at + len(query) + width)
    return ("…" if start else "") + " ".join(text[start:end].split()) + ("…" if end < len(text) else "")


def out(conversations, query: str = "", *, detail: bool = False) -> list[dict]:
    conversations = list(conversations)
    people = _people([c.user_id for c in conversations if c.user_id] +
                     [p for c in conversations for p in c.participant_ids])
    contacts = _contacts([pk for c in conversations for pk in c.contact_ids])
    files: dict = {}
    for record in ConversationFile.objects.filter(conversation__in=[c.pk for c in conversations]):
        files.setdefault(record.conversation_id, []).append(record)
    kinds = {k["key"]: k for k in options.kinds()}
    result = []
    for c in conversations:
        mine = files.get(c.pk, [])
        match = ""
        if query:
            match = snippet(c.notes, query) if query.lower() in c.notes.lower() else ""
            if not match:
                hit = next((f for f in mine if query.lower() in f.text.lower()), None)
                match = snippet(hit.text, query) if hit else ""
        row = {
            "id": str(c.id), "organization_id": str(c.organization_id), "organization_name": c.organization.name,
            "organization_display_id": c.organization.display_id, "company_id": str(c.company_id),
            "kind": c.kind, "kind_label": c.kind_label or kinds.get(c.kind, {}).get("label", c.kind),
            "tone": kinds.get(c.kind, {}).get("tone", 1),
            "occurred_at": c.occurred_at.isoformat(), "duration_minutes": c.duration_minutes,
            "location": c.location, "link": c.link, "outcome": c.outcome, "next_step": c.next_step,
            "snippet": snippet(c.notes, ""), "match": match,
            "contacts": [{"id": pk, **contacts[pk]} for pk in c.contact_ids if pk in contacts],
            "participants": [{"id": pk, "name": people[pk]} for pk in c.participant_ids if pk in people],
            "user_id": c.user_id, "user_name": people.get(c.user_id, ""),
            "created_at": c.created_at.isoformat(), "updated_at": c.updated_at.isoformat(),
            "files": [file_out(f) for f in mine],
            "activity_id": str(c.activity_id) if c.activity_id else None,
        }
        if detail:
            row["notes"] = c.notes
        result.append(row)
    return result


def search(user, params: dict) -> tuple[list[Conversation], int]:
    """Gespraeche nach Organisation, Art, Zeitraum, Teilnehmer und Text - neueste zuerst."""
    queryset = visible(user)
    if params.get("organization_id"):
        queryset = queryset.filter(organization_id=params["organization_id"])
    kinds = [k for k in str(params.get("kind") or "").split(",") if k]
    if kinds:
        queryset = queryset.filter(kind__in=kinds)
    start = parse_date(str(params.get("from") or ""))
    if start:
        queryset = queryset.filter(occurred_at__date__gte=start)
    end = parse_date(str(params.get("to") or ""))
    if end:
        queryset = queryset.filter(occurred_at__date__lte=end)
    if params.get("days"):
        try:
            queryset = queryset.filter(occurred_at__gte=timezone.now() - timedelta(days=int(params["days"])))
        except (TypeError, ValueError):
            pass
    query = str(params.get("q") or "").strip()[:200]
    if query:
        queryset = queryset.filter(
            Q(notes__icontains=query) | Q(outcome__icontains=query) | Q(next_step__icontains=query)
            | Q(location__icontains=query) | Q(kind_label__icontains=query) | Q(organization__name__icontains=query)
            | Q(files__text__icontains=query)
        ).distinct()
    rows = list(queryset.order_by("-occurred_at")[:SCAN_LIMIT])
    person = params.get("participant")
    if person not in (None, ""):
        try:
            pid = int(person)
        except (TypeError, ValueError):
            pid = None
        rows = [c for c in rows if pid is not None and (c.user_id == pid or pid in c.participant_ids)]
    total = len(rows)
    try:
        offset = max(0, int(params.get("offset") or 0))
        limit = min(LIST_LIMIT, max(1, int(params.get("limit") or 50)))
    except (TypeError, ValueError):
        offset, limit = 0, 50
    return rows[offset:offset + limit], total
