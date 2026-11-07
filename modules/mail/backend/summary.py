"""Wie eine Mail nach aussen aussieht - als `dict`, nie als Modell (API, `public/`, Signal)."""

from __future__ import annotations

from .models import Attachment, Link, Message
from .targets import active


def attachment_out(attachment: Attachment) -> dict:
    return {"id": str(attachment.id), "name": attachment.name, "size": attachment.size,
            "content_type": attachment.content_type, "url": f"/api/mail/attachments/{attachment.id}"}


def link_out(link: Link, user=None) -> dict | None:
    """
    Eine Zuordnung - nur, solange das Ziel angeboten wird (Erweiterung an) und es noch gibt; mit `user` nur,
    wenn das Konto das Ziel sieht (`visible` des Ziels).
    """
    target = active(link.target)
    if target is None:
        return None
    if user is not None and target.visible is not None:
        try:
            if not target.visible(user, link.target_id):
                return None
        except Exception:  # noqa: BLE001 - im Zweifel nicht zeigen
            return None
    try:
        described = target.describe(link.target_id) or None
    except Exception:  # noqa: BLE001 - ein Ziel haelt die Mail nicht auf
        described = None
    if described is None:
        return None
    return {"id": str(link.id), "target": link.target, "target_id": link.target_id, "kind": target.label,
            "label": described.get("label") or link.label, "href": described.get("href") or "", "auto": link.auto}


def message_summary(message: Message) -> dict:
    """Kopf und Text einer Mail - fuer Signal und Erweiterungen."""
    return {
        "id": str(message.id), "mailbox_id": str(message.mailbox_id), "company_id": str(message.company_id),
        "all_companies": message.mailbox.all_companies, "direction": message.direction,
        "message_id": message.message_id, "thread_key": message.thread_key, "subject": message.subject,
        "from_name": message.from_name, "from_addr": message.from_addr, "reply_to": message.reply_to,
        "to": message.to, "cc": message.cc, "date": message.date.isoformat() if message.date else None,
        "text": message.text, "automatic": message.automatic,
        # Was der Mailserver ueber den Absender sagt - und ob eine Erweiterung ihm trauen darf.
        "sender_check": message.sender_check, "sender_trusted": message.sender_trusted,
        "reply_address": message.reply_address,
        "attachments": [{"id": str(a.id), "name": a.name, "size": a.size} for a in message.attachments.all()],
    }


def _has_html(message: Message) -> bool:
    """Ob es eine HTML-Ansicht gibt - mit `html_size` (annotiert, `html` nicht geladen) ohne das HTML zu lesen."""
    size = getattr(message, "html_size", None)
    return bool(size) if size is not None else bool(message.html)


def message_out(message: Message, *, full: bool = True, user=None) -> dict:
    """Fuer die Oberflaeche: ohne `full` nur, was eine Liste braucht."""
    data = {
        "id": str(message.id), "mailbox_id": str(message.mailbox_id), "mailbox": message.mailbox.label,
        "direction": message.direction, "thread_key": message.thread_key, "subject": message.subject,
        "from_name": message.from_name, "from_addr": message.from_addr,
        "to": message.to, "date": message.date.isoformat() if message.date else None,
        "preview": " ".join(message.text.split())[:160], "automatic": message.automatic,
    }
    if full:
        data.update({
            "cc": message.cc, "reply_to": message.reply_to, "reply_address": message.reply_address,
            "reply_to_ignored": message.reply_to_ignored, "sender_check": message.sender_check,
            "text": message.text, "from_html": message.from_html, "has_html": _has_html(message),
            "truncated": message.truncated,
            "sent_by": (message.sent_by.get_full_name() or message.sent_by.get_username()) if message.sent_by else "",
            "attachments": [attachment_out(a) for a in message.attachments.all()],
            "links": [out for out in (link_out(link, user) for link in message.links.all()) if out],
        })
    return data
