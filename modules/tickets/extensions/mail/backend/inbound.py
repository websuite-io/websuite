"""
Mail → Ticket.

Eine neue Mail an ein Postfach fuer Tickets (`TicketMailbox`):

1. **Automatische Mails** (Abwesenheit, Liste, Rueckläufer) werden nie Tickets und nie Eintraege -
   so entsteht keine Schleife mit einer Abwesenheitsnotiz.
2. **Gehoert sie zu einem Ticket?** Dieselbe Unterhaltung (`thread_key`, gespeichert als
   `external_id` des Tickets) oder die Nummer im Betreff („[Ticket O12T3]“, so gehen unsere Antworten
   hinaus) - aber **nur, wenn der Absender dazugehoert** (`_belongs`): er hat in dieser Unterhaltung
   schon geschrieben, ist der Empfaenger der Antworten oder Kontakt der Organisation des Tickets, und
   der Mailserver hat ihn nicht verworfen (`sender_trusted`). Dann ein Eintrag „vom Kunden“ im Verlauf;
   ein erledigtes oder wartendes Ticket wird wieder offen. Eine Nummer gilt nur im Unternehmen des
   Postfachs (bei einem Postfach fuer alle: im Unternehmen des Tickets, mit derselben Pruefung).
   Schreibt ein Fremder in die Unterhaltung, bleibt die Mail ohne Zuordnung (das Team entscheidet).
3. **Sonst** ein neues Ticket im Unternehmen des Postfachs, an der Organisation des Absenders, wenn das
   CRM ihn kennt (Kontakt mit dieser Adresse) und der Absender bestaetigt ist. Der Absender ist nur ein
   Hinweis zur Zuordnung - er gibt keine Rechte und sieht nichts. Wohin Antworten gehen, haelt
   `MailTicket` beim Anlegen fest.

Anhaenge der Mail kommen an den Eintrag (Typ am Inhalt, wie jeder Anhang eines Tickets).
"""

from __future__ import annotations

import hashlib
import logging
import re

from django.core.exceptions import ValidationError
from django.db.models import Q

from modules.crm.public import Contact, Organization, contact_by_email, organization_fits_company
from modules.mail.public import attachment_content, link_message, linked_messages
from modules.tickets.public import (
    Ticket,
    add_external_attachment,
    add_external_comment,
    importing,
    merged_into,
    upsert_external_ticket,
    visible_tickets,
)

from .models import MailTicket, TicketMailbox

log = logging.getLogger(__name__)

SOURCE = "mail"
TARGET = "tickets.ticket"
TAG = re.compile(r"\[Ticket ([A-Z0-9-]{2,80})\]")


def thread_id(message: dict) -> str:
    """Die Kennung einer Unterhaltung fuer `Ticket.external_id` (hoechstens 100 Zeichen)."""
    digest = hashlib.sha256(message["thread_key"].encode("utf-8", "replace")).hexdigest()[:40]
    return f"{message['mailbox_id']}:{digest}"


def tag_for(ticket_number: str) -> str:
    return f"[Ticket {ticket_number}]"


def _belongs(ticket: Ticket, message: dict) -> bool:
    """
    Gehoert der Absender zu diesem Ticket? Nummer und Message-ID sind leicht erraten - der Absender muss
    schon dabei sein: Empfaenger der Antworten, Absender einer Mail des Tickets oder Kontakt seiner
    Organisation. Ein Absender, den der Mailserver nicht bestaetigt, gehoert nie dazu.
    """
    address = (message.get("from_addr") or "").lower()
    if not address or message.get("sender_trusted") is not True:
        return False
    recipient = MailTicket.objects.filter(ticket_id=str(ticket.pk)).values_list("recipient", flat=True).first()
    if recipient and recipient.lower() == address:
        return True
    if any(m["direction"] == "in" and (m["from_addr"] or "").lower() == address and m["id"] != message["id"]
           for m in linked_messages(TARGET, ticket.pk)):
        return True
    if ticket.organization_id:
        # Eine unbestaetigte Adresse (aus dem Kunden-Portal, `Contact.email_unconfirmed`) gehoert nicht dazu.
        if Contact.objects.filter(organization_id=ticket.organization_id, email__iexact=address,
                                  email_unconfirmed=False).exists():
            return True
        return Organization.objects.filter(pk=ticket.organization_id, email__iexact=address).exists()
    return False


def _ticket_for(message: dict) -> tuple[Ticket | None, bool]:
    """Das Ticket der Mail und ob die Unterhaltung schon einem gehoert - `(None, …)`: keins, das passt."""
    ticket = Ticket.objects.filter(external_source=SOURCE, external_id=thread_id(message)).first()
    if ticket is None and Ticket.all_objects.filter(external_source=SOURCE, external_id=thread_id(message)).exists():
        # Das Ticket der Unterhaltung liegt im Papierkorb (Core 1.3.8): kein Eintrag, kein zweites Ticket
        # unter derselben Kennung - die Mail bleibt ohne Zuordnung im Postfach.
        return None, True
    if ticket is None:
        # Das Ticket der Unterhaltung wurde zusammengefuehrt (Ticket 0.6) - es gilt das Ziel.
        ticket = merged_into(SOURCE, thread_id(message))
    if ticket is not None:
        return (ticket if _belongs(ticket, message) else None), True
    match = TAG.search(message.get("subject") or "")
    if match:
        candidates = Ticket.objects.filter(display_id=match.group(1))
        if not message.get("all_companies"):
            # Nur ein Ticket desselben Unternehmens - eine Nummer im Betreff ist leicht erraten.
            candidates = candidates.filter(company_id=message["company_id"])
        for found in candidates.order_by("created_at")[:20]:
            if _belongs(found, message):
                return found, False
    return None, False


def author_of(message: dict) -> str:
    """Wer schrieb - die Adresse immer dabei, damit ein Name niemanden vortaeuscht."""
    name, addr = (message.get("from_name") or "").strip(), message.get("from_addr") or ""
    return (f"{name} <{addr}>" if name and "@" not in name else addr)[:150]


def _organization(message: dict) -> str | None:
    if message.get("sender_trusted") is not True:
        return None  # ungeprueft: ein Ticket ohne Organisation, das Team ordnet zu
    found = contact_by_email(message.get("from_addr") or "")
    if not found:
        return None
    fits = message.get("all_companies") or organization_fits_company(found["organization_id"], message["company_id"])
    return found["organization_id"] if fits else None


def _attachments(ticket_id, message: dict, event_external_id: str = "") -> None:
    for item in message.get("attachments") or []:
        content = attachment_content(item["id"])
        if content is None:
            continue
        name, data = content
        try:
            add_external_attachment(ticket_id, SOURCE, f"mail:{item['id']}", name=name, content=data,
                                    event_external_id=event_external_id)
        except ValueError:  # zu gross, zu viele - die Mail selbst bleibt in Mail
            log.info("Anhang %s nicht ans Ticket", item["id"])


def _category(message: dict) -> str:
    return TicketMailbox.objects.filter(mailbox_id=message["mailbox_id"]).values_list("category", flat=True).first() or ""


def on_merged(sender, source_id, target_id, source_display_id, **kwargs) -> None:
    """Zusammengefuehrt (Ticket 0.6): die Mails, der Empfaenger der Antworten und der Ausgang ziehen mit."""
    from .models import Outbox

    target = Ticket.objects.filter(pk=target_id).only("pk", "display_id").first()
    if target is None:
        return
    for message in linked_messages(TARGET, source_id):
        link_message(message["id"], TARGET, target.pk, label=target.display_id, auto=True)
    if MailTicket.objects.filter(ticket_id=str(target_id)).exists():
        MailTicket.objects.filter(ticket_id=str(source_id)).delete()
    else:
        MailTicket.objects.filter(ticket_id=str(source_id)).update(ticket_id=str(target_id))
    Outbox.objects.filter(ticket_id=str(source_id)).update(ticket_id=str(target_id))


def merge_check(sender, source, target, **kwargs) -> list[dict]:
    """Was mitzieht: die Mails des doppelten Tickets."""
    return [{"moves": {"mails": len(linked_messages(TARGET, source.pk))}}]


def on_received(sender, message: dict, **kwargs) -> None:
    if message.get("direction") != "in" or message.get("automatic"):
        return
    if not TicketMailbox.objects.filter(mailbox_id=message["mailbox_id"]).exists():
        return
    author = author_of(message)
    ticket, thread = _ticket_for(message)
    if ticket is None and thread:
        # In der Unterhaltung eines Tickets, aber nicht von jemandem, der dazugehoert: kein Eintrag,
        # kein neues Ticket unter derselben Kennung - die Mail bleibt ohne Zuordnung.
        log.info("Mail %s: Absender gehoert nicht zum Ticket der Unterhaltung", message["id"])
        return
    if ticket is not None:
        body = message.get("text") or ""
        if add_external_comment(ticket.pk, SOURCE, message["id"], body=body, author_name=author, from_customer=True):
            if ticket.status in (Ticket.DONE, Ticket.WAITING):
                with importing(SOURCE):
                    ticket.status = Ticket.OPEN
                    ticket.save()
            _attachments(ticket.pk, message, event_external_id=message["id"])
    else:
        title = (message.get("subject") or "").strip() or (message.get("text") or "")[:80] or author
        result = upsert_external_ticket(SOURCE, thread_id(message), organization_id=_organization(message),
                                        title=title, description=message.get("text") or "", status=Ticket.OPEN,
                                        company_id=None if message.get("all_companies") else message["company_id"],
                                        author_name=author, category=_category(message))
        if not result.get("id"):
            return
        ticket = Ticket.objects.get(pk=result["id"])
        if result.get("created"):
            MailTicket.objects.get_or_create(ticket_id=str(ticket.pk), defaults={
                "mailbox_id": message["mailbox_id"], "message_id": message["id"],
                "recipient": (message.get("reply_address") or message.get("from_addr") or "")[:254]})
        _attachments(ticket.pk, message)
    link_message(message["id"], TARGET, ticket.pk, label=ticket.display_id, auto=True)


# --- Ziel fuer Mail -----------------------------------------------------------------------------


def search(user, text: str, limit: int) -> list[dict]:
    query = visible_tickets(user)
    if text:
        query = query.filter(Q(title__icontains=text) | Q(display_id__icontains=text))
    return [{"id": str(pk), "label": f"{display} {title}".strip(), "detail": ""}
            for pk, display, title in query.order_by("-updated_at").values_list("pk", "display_id", "title")[:limit]]


def describe(target_id) -> dict | None:
    try:
        row = Ticket.objects.filter(pk=target_id).values_list("display_id", "title").first()
    except (ValueError, ValidationError):
        return None
    return {"label": f"{row[0]} {row[1]}".strip(), "href": f"/tickets/ticket/{target_id}"} if row else None


def visible(user, target_id) -> bool:
    """Sieht das Konto das Ticket (Unternehmen, Freigabe der Tickets) - sonst zeigt die Mail die Zuordnung nicht."""
    try:
        return visible_tickets(user).filter(pk=target_id).exists()
    except (ValueError, ValidationError):
        return False


def allowed(user, target_id) -> bool:
    """
    Eine Mail an ein Ticket haengen ist Schreiben am Ticket: Modul nutzbar, Schreibrecht in der Tabelle
    und das Ticket aenderbar - wie `/api/db`.
    """
    from core.backend.database.db_api import access_level, base_queryset, missing_write_rights
    from core.backend.platform.module_gate import module_usable
    from core.backend.registry import TABLES

    table = TABLES.get("tickets_tickets")
    if table is None or not module_usable(user, "tickets") or access_level(table, user) != "write":
        return False
    if missing_write_rights(table, user, dict.fromkeys(table.write_rights or ())):
        return False
    try:
        return base_queryset(table, user, write=True).filter(pk=target_id).exists()
    except (ValueError, ValidationError):
        return False
