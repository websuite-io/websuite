"""
`/api/mail` - Postfaecher, Eingang, Unterhaltungen, Zuordnung, Antworten.

Nur mit Sitzung, nie mit einem API-Schluessel (`session_only` in `apps.py`): Mails sind Daten nach
aussen, und Antworten gehen nach aussen. Jeder Endpunkt prueft zuerst das Recht (`access.py`):
lesen `mail.read` und die Gruppen des Postfachs, senden `mail.send`, Postfaecher verwalten nur ein
Administrator mit frischer Anmeldung. Abgeschaltet antwortet die Tuer des Core mit 404.
"""

from __future__ import annotations

import re
import uuid

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.db.models.functions import Length
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database.companies import clean_groups, creation_company
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.platform.connections import get as get_connection

from . import access, htmlview, net, send, store
from .models import Attachment, Link, Mailbox, MailSettings, Message
from .summary import link_out, message_out
from .targets import active, active_targets

router = Router(auth=django_auth)

#: Hoechstens so viele Unterhaltungen zeigt der Eingang auf einmal.
THREADS = 200
MAX_QUERY = 100
MB = 1024 * 1024
#: Grenze je Postfach und Tag in MB: so viel darf ein Admin einstellen.
MAX_MB_PER_DAY = 100_000
_AUTHSERV = re.compile(r"[A-Za-z0-9._-]{1,100}")


def mailbox_out(mailbox: Mailbox, *, admin: bool) -> dict:
    data = {"id": str(mailbox.id), "label": mailbox.label, "active": mailbox.active}
    if admin:
        connection = get_connection(mailbox.connection_id, kind=net.KIND)
        data.update({
            "connection_id": mailbox.connection_id, "connection": connection.label if connection else "",
            "address": (connection.options or {}).get("address", "") if connection else "",
            "company_id": str(mailbox.company_id), "company_name": mailbox.company.name,
            "all_companies": mailbox.all_companies, "groups": mailbox.groups, "folder": mailbox.folder,
            "mark_seen": mailbox.mark_seen, "sender_check": mailbox.sender_check, "authserv_id": mailbox.authserv_id,
            "max_mb_per_day": mailbox.max_bytes_per_day // MB,
            "last_fetch_at": mailbox.last_fetch_at.isoformat() if mailbox.last_fetch_at else None,
            "last_fetch_ok": mailbox.last_fetch_ok, "last_error": mailbox.last_error,
            "messages": mailbox.messages.count(),
        })
    return data


def _find_mailbox(user, mailbox_id) -> Mailbox:
    try:
        mailbox = access.visible_mailboxes(user).select_related("company").filter(pk=mailbox_id).first()
    except (ValueError, TypeError, ValidationError):
        mailbox = None
    if mailbox is None:
        raise HttpError(404, tr("Dieses Postfach gibt es nicht."))
    return mailbox


def _apply(mailbox: Mailbox, body: dict, user) -> None:
    label = " ".join(str(body.get("label") or "").split())[:100]
    connection_id = str(body.get("connection_id") or "")
    connection = get_connection(connection_id, kind=net.KIND)
    if connection is None:
        raise HttpError(400, tr("Bitte eine Verbindung der Art Postfach wählen."))
    mailbox.label = label or connection.label
    mailbox.connection_id = str(connection.id)
    if "company_id" in body or mailbox.company_id is None:
        mailbox.company_id = creation_company(user, body.get("company_id") or None).pk
    mailbox.all_companies = body.get("all_companies") is True
    try:
        mailbox.groups = clean_groups(body.get("groups") or [])
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error
    folder = " ".join(str(body.get("folder") or "INBOX").split())[:200]
    mailbox.folder = folder or "INBOX"
    mailbox.mark_seen = body.get("mark_seen") is True
    check = body.get("sender_check", mailbox.sender_check or Mailbox.AUTO)
    if check not in dict(Mailbox.CHECKS):
        raise HttpError(400, tr("Diese Prüfung des Absenders gibt es nicht."))
    mailbox.sender_check = check
    ids = [part for part in re.split(r"[\s,;]+", str(body.get("authserv_id") or "")) if part][:10]
    if any(not _AUTHSERV.fullmatch(part) for part in ids):
        raise HttpError(400, tr("Die Kennung des Mailservers ist ein Name wie mx.firma.de (mehrere mit Komma)."))
    mailbox.authserv_id = ", ".join(ids)[:200]
    if "max_mb_per_day" in body:
        try:
            megabytes = int(body.get("max_mb_per_day"))
        except (TypeError, ValueError):
            megabytes = 0
        if not 1 <= megabytes <= MAX_MB_PER_DAY:
            raise HttpError(400, tr("Die Grenze je Tag ist eine Zahl von 1 bis {max} MB.", max=MAX_MB_PER_DAY))
        mailbox.max_bytes_per_day = megabytes * MB
    mailbox.active = body.get("active") is not False


@router.get("/mailboxes")
def list_mailboxes(request):
    access.require_read(request.user)
    admin = bool(request.user.is_staff)
    boxes = access.visible_mailboxes(request.user).select_related("company")
    from core.backend.registry.rights import has_right

    return {"mailboxes": [mailbox_out(m, admin=admin) for m in boxes], "admin": admin,
            "can_send": has_right(request.user, access.SEND)}


@router.post("/mailboxes")
def create_mailbox(request, body: dict = Body(...)):
    access.require_admin(request.user)
    require_recent_login(request)
    mailbox = Mailbox()
    _apply(mailbox, body, request.user)
    mailbox.save()
    return mailbox_out(Mailbox.objects.select_related("company").get(pk=mailbox.pk), admin=True)


@router.put("/mailboxes/{mailbox_id}")
def update_mailbox(request, mailbox_id: uuid.UUID, body: dict = Body(...)):
    access.require_admin(request.user)
    require_recent_login(request)
    mailbox = _find_mailbox(request.user, mailbox_id)
    _apply(mailbox, body, request.user)
    mailbox.save()
    return mailbox_out(Mailbox.objects.select_related("company").get(pk=mailbox.pk), admin=True)


@router.delete("/mailboxes/{mailbox_id}")
def delete_mailbox(request, mailbox_id: uuid.UUID):
    """Das Postfach und seine abgeholten Mails hier - am Server bleibt alles."""
    access.require_admin(request.user)
    require_recent_login(request)
    _find_mailbox(request.user, mailbox_id).delete()
    return {"ok": True}


@router.post("/mailboxes/{mailbox_id}/fetch")
def fetch_now(request, mailbox_id: uuid.UUID):
    """„Jetzt abrufen“ - ein Fehlschlag ist eine Antwort, kein Fehlerstatus."""
    access.require_admin(request.user)
    mailbox = _find_mailbox(request.user, mailbox_id)
    try:
        new = store.fetch_mailbox(mailbox)
    except net.MailError as error:
        return {"ok": False, "new": 0, "detail": str(error)}
    return {"ok": True, "new": new, "detail": ""}


@router.get("/threads")
def list_threads(request, mailbox: str = "", q: str = "", filter: str = ""):
    """Die Unterhaltungen, die neueste Mail zuerst; `filter=unassigned`: ohne Zuordnung."""
    access.require_read(request.user)
    messages = access.visible_messages(request.user).select_related("mailbox").defer("html")
    if mailbox:
        messages = messages.filter(mailbox=_find_mailbox(request.user, mailbox))
    for word in q.strip()[:MAX_QUERY].split()[:8]:
        messages = messages.filter(Q(subject__icontains=word) | Q(from_addr__icontains=word)
                                   | Q(from_name__icontains=word) | Q(text__icontains=word))
    if filter == "unassigned":
        names = [t.name for t in active_targets()]
        assigned = access.visible_messages(request.user).filter(links__target__in=names).values("thread_key")
        messages = messages.exclude(thread_key__in=assigned)
    seen: dict[tuple, dict] = {}
    for message in messages.order_by("-date", "-created_at")[: THREADS * 5]:
        key = (message.mailbox_id, message.thread_key)
        if key in seen:
            seen[key]["count"] += 1
            continue
        if len(seen) >= THREADS:
            continue
        seen[key] = {**message_out(message, full=False), "count": 1}
    threads = list(seen.values())
    return {"threads": threads}


@router.get("/threads/{message_id}")
def get_thread(request, message_id: uuid.UUID):
    """Die Unterhaltung einer Mail, aelteste zuerst - mit Anhaengen und Zuordnungen."""
    access.require_read(request.user)
    message = access.find_message(request.user, message_id)
    rows = (Message.objects.filter(mailbox=message.mailbox, thread_key=message.thread_key)
            .select_related("mailbox", "sent_by").prefetch_related("attachments", "links")
            .defer("html").annotate(html_size=Length("html"))
            .order_by("date", "created_at")[:200])
    from core.backend.registry.rights import has_right

    return {"subject": message.subject, "mailbox": message.mailbox.label, "mailbox_id": str(message.mailbox_id),
            "can_send": has_right(request.user, access.SEND) and bool(message.mailbox.active),
            "messages": [message_out(m, user=request.user) for m in rows]}


@router.get("/messages/{message_id}/html")
def get_html(request, message_id: uuid.UUID):
    """
    Die HTML-Ansicht einer Mail: ein Dokument fuer `srcdoc` (bereinigt, mit CSP) und die Zahl der blockierten
    Bilder von aussen. 404, wenn die Mail kein HTML hat.
    """
    access.require_read(request.user)
    message = access.find_message(request.user, message_id)
    if not message.html:
        raise HttpError(404, tr("Diese Mail hat keine HTML-Ansicht."))
    document, blocked = htmlview.document(message.html)
    return {"document": document, "blocked": blocked}


@router.post("/messages/{message_id}/html/images")
def get_html_with_images(request, message_id: uuid.UUID):
    """
    „Bilder laden“: der Server holt die Bilder von aussen (nur Ziele im Internet, ohne Cookies, begrenzt) und
    bettet sie ein - der Browser spricht nie mit dem Absender. POST: es geht etwas nach aussen.
    """
    access.require_read(request.user)
    message = access.find_message(request.user, message_id)
    if not message.html:
        raise HttpError(404, tr("Diese Mail hat keine HTML-Ansicht."))
    document, blocked = htmlview.document(message.html, htmlview.load_images(message.html))
    return {"document": document, "blocked": blocked}


@router.get("/attachments/{attachment_id}")
def get_attachment(request, attachment_id: uuid.UUID, download: bool = False):
    access.require_read(request.user)
    attachment = Attachment.objects.filter(pk=attachment_id,
                                           message__in=access.visible_messages(request.user)).first()
    if attachment is None:
        raise HttpError(404, tr("Diesen Anhang gibt es nicht."))
    from .files import serve

    return serve(attachment, download=download)


@router.get("/targets")
def search_targets(request, q: str = ""):
    """Ziele fuer „Zuordnen“ - aus den Erweiterungen, die an sind, nur was das Konto sieht."""
    access.require_read(request.user)
    text = q.strip()[:MAX_QUERY]
    groups = []
    for target in active_targets():
        try:
            found = list(target.search(request.user, text, 10) or [])[:10]
        except Exception:  # noqa: BLE001 - ein Ziel haelt die Suche nicht auf
            found = []
        groups.append({"target": target.name, "kind": target.label,
                       "results": [{"id": str(r["id"]), "label": str(r.get("label") or "")[:200],
                                    "detail": str(r.get("detail") or "")[:200]} for r in found]})
    return {"groups": groups}


@router.post("/messages/{message_id}/links")
def add_link(request, message_id: uuid.UUID, body: dict = Body(...)):
    """Von Hand zuordnen - die ganze Unterhaltung haengt dann am Ziel."""
    access.require_read(request.user)
    message = access.find_message(request.user, message_id)
    target = active(str(body.get("target") or ""))
    target_id = str(body.get("target_id") or "")[:64]
    if target is None or not target_id:
        raise HttpError(400, tr("Dieses Ziel gibt es nicht."))
    if not target.allowed(request.user, target_id):
        raise HttpError(404, tr("Dieses Ziel gibt es nicht."))
    described = target.describe(target_id) or {}
    link, created = Link.objects.get_or_create(message=message, target=target.name, target_id=target_id,
                                               defaults={"label": str(described.get("label") or "")[:200],
                                                         "auto": False, "created_by": request.user})
    if not created and link.auto:
        Link.objects.filter(pk=link.pk).update(auto=False, created_by=request.user)
        link.auto = False
    return link_out(link, request.user) or {}


@router.delete("/messages/{message_id}/links/{link_id}")
def remove_link(request, message_id: uuid.UUID, link_id: uuid.UUID):
    access.require_read(request.user)
    message = access.find_message(request.user, message_id)
    link = message.links.filter(pk=link_id).first()
    if link is None:
        raise HttpError(404, tr("Diese Zuordnung gibt es nicht."))
    target = active(link.target)
    if target is None or not target.allowed(request.user, link.target_id):
        raise HttpError(404, tr("Diese Zuordnung gibt es nicht."))
    link.delete()
    return {"ok": True}


@router.post("/messages/{message_id}/reply")
def reply(request, message_id: uuid.UUID, body: dict = Body(...)):
    access.require_send(request.user)
    message = access.find_message(request.user, message_id)
    if not message.mailbox.active:
        raise HttpError(400, tr("Dieses Postfach ist ausgeschaltet."))
    try:
        sent = send.reply(message, str(body.get("body") or ""), user=request.user)
    except net.MailError as error:
        raise HttpError(400, str(error)) from error
    return message_out(sent, user=request.user)


@router.get("/settings")
def get_settings(request):
    access.require_admin(request.user)
    return {"interval_minutes": MailSettings.current().interval_minutes}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    access.require_admin(request.user)
    try:
        minutes = int(body.get("interval_minutes"))
    except (TypeError, ValueError):
        raise HttpError(400, tr("Der Abstand ist eine Zahl von Minuten (0 bis 1440).")) from None
    if not 0 <= minutes <= 1440:
        raise HttpError(400, tr("Der Abstand ist eine Zahl von Minuten (0 bis 1440)."))
    current = MailSettings.current()
    current.interval_minutes = minutes
    current.save()
    return {"interval_minutes": minutes}
