"""
„Fragen Sie uns“ - die KI im Kunden-Portal (KI 0.3).

**Kunden** (`/api/portal/ki`, Portal-Konten): `GET /status` sagt, ob es den Chat gibt (der Knopf
erscheint nur dann), `POST /ask` beantwortet die Frage als Strom - wie der Chat des Teams, nur dass
der Browser den Verlauf mitschickt, weil hier nichts gespeichert wird. Jede Anfrage beginnt mit
`portal_scope`: Organisation und Rechte des Zugangs; daraus baut `context.py` den Kontext. Ein
Zugang „nur lesen“ darf fragen; die Kundenansicht des Teams nicht (`require_subject` weist POST ab,
und `/status` sagt ihr „aus“).

**Bremse**, strenger als im Team: `PER_MINUTE` je Zugang im Zwischenspeicher, die Tageslimits je
Zugang und je Organisation aus den Einstellungen in der Datenbank (`AskCount`, nur die Zahl). Frage hoechstens `MAX_QUESTION` Zeichen,
Antwort hoechstens `MAX_ANSWER`, Kontext hoechstens `context.MAX_CONTEXT`.

**Anbieter:** immer der des Servers (die Verbindung der Art `ki`, `server=True`) - nie ein Zugang
des Kunden-Kontos selbst; Adresse, Schluessel und Modell bleiben am Server.

**Werkzeuge:** keine. Die KI liest nur den Kontext, den `context.py` aus den Funktionen des Portals
baut; sie kann nichts anlegen oder aendern. Ein Anliegen daraus legt der Kunde selbst an
(„Daraus ein Anliegen machen“ fuellt nur das Formular vor, abgeschickt wird mit seinem Klick).

**Team** (`/api/kundenportal-ki`, nur Admins): die Einstellungen. „Antworten für Kunden“ gelten je
Unternehmen (Core 1.3.5, Stufe 4, `PortalKnowledge`): das gewählte, unter „Alle“ `company_id`. Ein
Zugang bekommt nur den Text seines Unternehmens als Kontext.
"""

import time

from django.core.cache import cache
from django.db.models import F, Sum
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database.companies import creation_company
from core.backend.i18n import tr
from core.backend.platform.models import Company
from core.backend.platform.portal_brand import several
from modules.crm.public import organization_summary
from modules.ki.public import ai_ready, stream_answer
from modules.kundenportal.public import portal_scope

from . import context
from .models import AskCount, PortalKiSettings, PortalKnowledge

portal_router = Router(auth=django_auth)
team_router = Router(auth=django_auth)

#: Was das Team in der Kundenansicht braucht - nur fuer `/status`, das dort ohnehin „aus“ sagt.
SEES = ("crm", "tickets")
PER_MINUTE = 5
MAX_QUESTION = 2_000
MAX_ANSWER = 2_000
#: So viele der letzten Nachrichten nimmt der Server aus dem Rumpf - der Rest des Verlaufs faellt weg.
HISTORY = 12
MAX_DAILY_LIMIT = 500
MAX_ORGANIZATION_LIMIT = 5_000
ROLES = ("user", "assistant")


def settings_out(settings: PortalKiSettings, company) -> dict:
    return {"ask_enabled": settings.ask_enabled, "knowledge": PortalKnowledge.text_of(company.pk),
            "company_id": str(company.pk), "daily_limit": settings.daily_limit,
            "organization_daily_limit": settings.organization_daily_limit, "ready": ai_ready(None)}


# --- Team (Admins) --------------------------------------------------------------


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die KI im Portal stellt nur ein Administrator ein."))


@team_router.get("/settings")
def team_settings(request, company_id: str = ""):
    require_admin(request)
    return settings_out(PortalKiSettings.load(), creation_company(request.user, company_id or None))


@team_router.put("/settings")
def put_team_settings(request, body: dict = Body(...)):
    require_admin(request)
    company = creation_company(request.user, body.get("company_id") or None)
    settings = PortalKiSettings.load()
    if "ask_enabled" in body:
        if not isinstance(body["ask_enabled"], bool):
            raise HttpError(400, tr("„ask_enabled“ muss wahr oder falsch sein."))
        settings.ask_enabled = body["ask_enabled"]
    if "knowledge" in body:
        knowledge = str(body.get("knowledge") or "").replace("\r\n", "\n").strip()
        if len(knowledge) > context.MAX_KNOWLEDGE:
            raise HttpError(400, tr("Der Text ist zu lang (höchstens {max} Zeichen).", max=context.MAX_KNOWLEDGE))
        PortalKnowledge.objects.update_or_create(company=company, defaults={"knowledge": knowledge})
    if "daily_limit" in body:
        limit = body["daily_limit"]
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_DAILY_LIMIT:
            raise HttpError(400, tr("Das Tageslimit ist eine Zahl von 1 bis {max}.", max=MAX_DAILY_LIMIT))
        settings.daily_limit = limit
    if "organization_daily_limit" in body:
        limit = body["organization_daily_limit"]
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_ORGANIZATION_LIMIT:
            raise HttpError(400, tr("Das Tageslimit je Organisation ist eine Zahl von 1 bis {max}.", max=MAX_ORGANIZATION_LIMIT))
        settings.organization_daily_limit = limit
    settings.save()
    return settings_out(settings, company)


# --- Kunden ---------------------------------------------------------------------


def _count(key: str, ttl: int) -> int:
    cache.add(key, 0, ttl)
    try:
        return cache.incr(key)
    except ValueError:  # gerade abgelaufen
        cache.set(key, 1, ttl)
        return 1


def asked_today(user) -> int:
    row = AskCount.objects.filter(user=user, day=timezone.localdate()).first()
    return row.count if row else 0


def organization_asked_today(organization_id) -> int:
    """Alle Fragen der Zugaenge dieser Organisation heute - fuer das Limit je Organisation (Kosten)."""
    found = AskCount.objects.filter(organization_id=str(organization_id), day=timezone.localdate()).aggregate(total=Sum("count"))
    return found["total"] or 0


def remaining(user, organization_id, settings: PortalKiSettings) -> int:
    return max(0, min(settings.daily_limit - asked_today(user),
                      settings.organization_daily_limit - organization_asked_today(organization_id)))


def throttle(user, organization_id, settings: PortalKiSettings) -> None:
    """
    Erst zaehlen, dann fragen - eine abgelehnte Frage zaehlt nicht. Pruefen und Zaehlen in einem
    Schritt: die Zeile der Organisation im CRM ist gesperrt (gleichzeitige Fragen derselben
    Organisation warten aufeinander), die eigene Zahl steigt nur mit `count < daily_limit`.
    """
    from django.db import transaction

    from modules.crm.public import Organization

    minute = _count(f"kundenportal.ki:{user.pk}:m:{int(time.time()) // 60}", 120)
    if minute > PER_MINUTE:
        raise HttpError(429, tr("Zu viele Fragen in kurzer Zeit - bitte warten Sie einen Moment."))
    limit = HttpError(429, tr("Das Tageslimit für Fragen ist erreicht - morgen gern wieder, oder stellen Sie ein Anliegen."))
    today, organization = timezone.localdate(), str(organization_id)
    with transaction.atomic():
        list(Organization.objects.select_for_update().filter(pk=organization_id).values_list("pk", flat=True))
        row, _created = AskCount.objects.get_or_create(user=user, day=today, defaults={"organization_id": organization})
        total = AskCount.objects.filter(organization_id=organization, day=today).exclude(pk=row.pk) \
            .aggregate(total=Sum("count"))["total"] or 0
        if row.organization_id == organization:
            total += row.count
        if total >= settings.organization_daily_limit:
            raise limit
        if not AskCount.objects.filter(pk=row.pk, count__lt=settings.daily_limit) \
                .update(count=F("count") + 1, organization_id=organization):
            raise limit


def _messages(body: dict) -> list[dict]:
    """Der Verlauf aus dem Rumpf - nur Rolle und Text, begrenzt, die letzte Nachricht vom Kunden."""
    raw = body.get("messages")
    if not isinstance(raw, list) or not raw:
        raise HttpError(400, tr("Die Nachricht ist leer."))
    messages = []
    for entry in raw[-HISTORY:]:
        if not isinstance(entry, dict) or entry.get("role") not in ROLES:
            continue
        content = str(entry.get("content") or "").strip()
        if not content:
            continue
        limit = MAX_QUESTION if entry["role"] == "user" else MAX_ANSWER
        if entry["role"] == "user" and len(content) > limit:
            raise HttpError(400, tr("Die Nachricht ist zu lang (höchstens {max} Zeichen).", max=limit))
        messages.append({"role": entry["role"], "content": content[:limit]})
    if not messages or messages[-1]["role"] != "user":
        raise HttpError(400, tr("Die Nachricht ist leer."))
    return messages


@portal_router.get("/status")
def status(request):
    """Ob es „Fragen Sie uns“ fuer diesen Zugang gibt - ohne Daten. In der Kundenansicht des Teams: nein."""
    scope = portal_scope(request, preview_modules=SEES)
    settings = PortalKiSettings.load()
    enabled = settings.ask_enabled and not scope.preview
    return {"enabled": enabled, "ready": enabled and ai_ready(None),
            "remaining": remaining(request.user, scope.organization_id, settings) if enabled else 0}


@portal_router.post("/ask")
def ask(request, body: dict = Body(...)):
    """Eine Frage mit Verlauf (`{messages: [{role, content}]}`) - die Antwort kommt als Strom."""
    scope = portal_scope(request, preview_modules=SEES)
    settings = PortalKiSettings.load()
    if not settings.ask_enabled:
        raise HttpError(404, tr("Diesen Dienst gibt es nicht."))
    messages = _messages(body)
    if not ai_ready(None):
        raise HttpError(409, tr("Die KI ist gerade nicht verfügbar - bitte stellen Sie ein Anliegen."))
    throttle(request.user, scope.organization_id, settings)
    organization = organization_summary(scope.organization_id)
    # Bei mehreren Unternehmen spricht die KI fuer das des Zugangs - mit dessen Text, nie dem eines anderen.
    company = Company.objects.filter(pk=scope.company_id).first() if several() else None
    prompt = (context.system_prompt(organization["name"] if organization else "", company.name if company else "")
              + "\n\n" + context.build(scope, PortalKnowledge.text_of(scope.company_id)))
    return stream_answer(request.user, [{"role": "system", "content": prompt}, *messages], max_chars=MAX_ANSWER, server=True)
