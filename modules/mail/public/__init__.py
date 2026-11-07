"""
Die oeffentliche Schnittstelle von Mail fuer Python - fuer Erweiterungen anderer Module (`crm.mail`,
`tickets.mail`), die `mail` in `depends_on` ihrer `extension.json` nennen.

- **Ereignis:** `mail_received` - nach dem Speichern jeder empfangenen Mail, Argument `message`
  (ein `dict`, siehe `message_summary`). Verbinden nur mit `connect_receiver(…, module=…)`.
- **Ziele:** `register_link_target` - eine Erweiterung bietet an, woran Mails haengen koennen; dann
  `link_message` (automatisch, etwa nach Adresse) und `messages_for_target` (die Mails eines Ziels,
  nur die, die das Konto lesen darf).
- **Senden:** `send_reply` antwortet aus dem Postfach der Mail in ihrer Unterhaltung.

Eine Mail kommt als `dict` heraus, nie als Modell. Wer welche Mails sieht, prueft Mail selbst
(`access.py`) - wer hier fragt, gibt das Konto mit.
"""

from __future__ import annotations

from django.core.exceptions import ValidationError

from core.backend.i18n import tr

from modules.mail.backend import access as _access
from modules.mail.backend import files as _files
from modules.mail.backend.events import mail_received
from modules.mail.backend.models import Attachment, Link, Mailbox, Message
from modules.mail.backend.net import MailError
from modules.mail.backend.summary import message_out, message_summary as _summary
from modules.mail.backend.targets import register_link_target

__all__ = [
    "MailError", "mail_received", "register_link_target", "link_message", "linked_targets",
    "messages_for_target", "linked_messages", "message_summary", "thread_summaries", "mailboxes", "send_reply",
    "attachment_content", "may_read", "can_reply", "ingest_raw", "raw_mail", "fetch_mailbox",
]


def _message(message_id) -> Message | None:
    try:
        return Message.objects.select_related("mailbox").filter(pk=message_id).first()
    except (ValueError, ValidationError, TypeError):
        return None


def may_read(user) -> bool:
    """Darf das Konto ueberhaupt Mails lesen (Recht `mail.read`)?"""
    return _access.may_read(user)


def can_reply(user, message_id) -> bool:
    """Darf das Konto auf diese Mail antworten? Recht „Mails senden“ und das Postfach lesen - wie in Mail."""
    from core.backend.registry.rights import has_right

    try:
        visible = _access.visible_messages(user).filter(pk=message_id).exists()
    except (ValueError, ValidationError, TypeError):
        return False
    return visible and has_right(user, _access.SEND)


def message_summary(message_id) -> dict | None:
    message = _message(message_id)
    return _summary(message) if message else None


def thread_summaries(message_id) -> list[dict]:
    """Die Mails der Unterhaltung einer Mail, aelteste zuerst (fuer Aufgaben ohne Konto)."""
    message = _message(message_id)
    if message is None:
        return []
    rows = Message.objects.filter(mailbox=message.mailbox, thread_key=message.thread_key).select_related("mailbox")
    # Nach der Abholzeit, nicht nach dem Datum der Mail - das setzt der Absender.
    return [_summary(m) for m in rows.order_by("created_at")[:200]]


def link_message(message_id, target: str, target_id, *, label: str = "", auto: bool = True, user=None) -> bool:
    """Eine Mail an ein Ziel haengen - einmal je Ziel. `True`, wenn neu."""
    message = _message(message_id)
    if message is None or not target_id:
        return False
    _, created = Link.objects.get_or_create(
        message=message, target=target, target_id=str(target_id)[:64],
        defaults={"label": label[:200], "auto": auto,
                  "created_by": user if getattr(user, "is_authenticated", False) else None})
    return created


def linked_targets(message_id, target: str) -> list[str]:
    """Die Kennungen der Ziele dieser Art, an denen die Mail haengt."""
    return list(Link.objects.filter(message_id=message_id, target=target).values_list("target_id", flat=True))


def linked_messages(target: str, target_id) -> list[dict]:
    """
    Die Mails an einem Ziel, aelteste zuerst (nach der Abholzeit, nicht nach dem Datum, das der Absender
    setzt) - fuer Aufgaben ohne Konto (etwa Antworten aus einem Ticket).
    """
    rows = (Message.objects.filter(links__target=target, links__target_id=str(target_id)).select_related("mailbox")
            .distinct().order_by("created_at")[:200])
    return [_summary(m) for m in rows]


def messages_for_target(user, target: str, target_id, *, limit: int = 50) -> list[dict]:
    """
    Die Mails an einem Ziel, neueste zuerst - mit den ganzen Unterhaltungen der zugeordneten Mails
    (auch die Antworten aus dem Postfach). Nur, was das Konto lesen darf (sonst leer).
    """
    from django.db.models import Q

    visible = _access.visible_messages(user)
    threads = set(visible.filter(links__target=target, links__target_id=str(target_id))
                  .values_list("mailbox_id", "thread_key")[:500])
    if not threads:
        return []
    condition = Q()
    for mailbox_id, thread_key in threads:
        condition |= Q(mailbox_id=mailbox_id, thread_key=thread_key)
    rows = (visible.filter(condition).select_related("mailbox").order_by("-date", "-created_at")
            [:max(1, min(limit, 200))])
    return [message_out(m, full=False) for m in rows]


def mailboxes() -> list[dict]:
    """Alle Postfaecher - fuer Einstellungen von Erweiterungen (nur Administratoren zeigen sie)."""
    return [{"id": str(m.id), "label": m.label, "company_id": str(m.company_id), "all_companies": m.all_companies,
             "active": m.active} for m in Mailbox.objects.all()]


def send_reply(message_id, body: str, *, user=None, tag: str = "", to: list[str] | None = None) -> dict:
    """
    Antwort auf diese Mail aus ihrem Postfach, in ihrer Unterhaltung; `tag` kommt in den Betreff (etwa
    die Nummer eines Tickets); `to` statt der Antwortadresse der Mail (etwa der festgehaltene Empfaenger
    eines Tickets). Wirft `MailError` mit einem Satz fuer Menschen. Ob `user` antworten darf,
    prueft der Aufrufer - Mail prueft Postfach, Empfaenger, Bremse und Demo-Sperre.
    """
    from modules.mail.backend.send import reply

    message = _message(message_id)
    if message is None:
        raise MailError(tr("Diese Mail gibt es nicht."))
    if not message.mailbox.active:
        raise MailError(tr("Dieses Postfach ist ausgeschaltet."))
    return _summary(reply(message, body, user=user, tag=tag, to=to))


def attachment_content(attachment_id) -> tuple[str, bytes] | None:
    """Name und Inhalt eines Anhangs - fuer Erweiterungen, die ihn weitergeben (Tickets)."""
    try:
        attachment = Attachment.objects.filter(pk=attachment_id).first()
    except (ValueError, ValidationError, TypeError):
        return None
    return (attachment.name, _files.read(attachment)) if attachment else None


def ingest_raw(mailbox_id, raw: bytes) -> dict | None:
    """
    Eine Mail (Bytes nach RFC 5322) in ein Postfach einspielen, als waere sie abgeholt - fuer Demo-Daten
    und Tests von Erweiterungen. Sendet `mail_received`. `None`, wenn es sie schon gibt.
    """
    from modules.mail.backend.store import ingest

    mailbox = Mailbox.objects.filter(pk=mailbox_id).first()
    message = ingest(mailbox, raw) if mailbox else None
    return _summary(message) if message else None


def fetch_mailbox(mailbox_id) -> int:
    """
    Ein Postfach jetzt abholen, wie der Zeitplan `mail.fetch` - die Zahl der neuen Mails. Fuer Tests von
    Erweiterungen gegen einen echten Mailserver; Fehler als `MailError` (und am Postfach).
    """
    from modules.mail.backend.store import fetch_mailbox as fetch

    mailbox = Mailbox.objects.filter(pk=mailbox_id).first()
    if mailbox is None:
        raise MailError(tr("Dieses Postfach gibt es nicht."))
    return fetch(mailbox)


def raw_mail(sender: str, name: str, subject: str, text: str, at, **kwargs) -> bytes:
    """Eine Mail als Bytes (fuer `ingest_raw`) - `to`, `headers`, `reply_to`, `references` wahlweise."""
    from modules.mail.backend.demo import raw_mail as build

    return build(sender, name, subject, text, at, **kwargs)
