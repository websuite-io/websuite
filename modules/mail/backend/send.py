"""
Senden aus einem Postfach - als Antwort in einer Unterhaltung.

- **Absender** ist immer das Postfach (Adresse und Name der Verbindung), nie eine Angabe der Anfrage.
- **Kopfzeilen** baut Django (`EmailMessage`): ein Zeilenumbruch in Betreff oder Adresse ist ein
  Fehler (`ValueError`), keine neue Kopfzeile - Header-Injection geht nicht. Empfaenger sind
  geprueft wie beim Abholen (`parse._address`).
- **Thread:** `In-Reply-To` und `References` der beantworteten Mail, Betreff mit „Re:“.
- **Bremse:** hoechstens `PER_USER_HOUR` Mails je Konto und `PER_MAILBOX_HOUR` je Postfach in der
  Stunde - gezaehlt an den gesendeten Mails. Gezaehlt und eingetragen wird in einem Schritt unter einer
  Sperre (Konto und Postfach, `select_for_update`), *vor* dem Senden: zwei Antworten zugleich kommen nicht
  beide an der Grenze vorbei. Scheitert das Senden, verschwindet der Eintrag wieder.
- **Frist:** das ganze Senden hoechstens `SEND_DEADLINE` Sekunden (`net.Deadline`).
- Gesendet wird ueber `net.connect_smtp` (Ziel und TLS geprueft, Demo gesperrt); die gesendete Mail
  steht danach im Thread.
"""

from __future__ import annotations

from datetime import timedelta
from email.utils import formataddr, make_msgid

from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from core.backend.i18n import tr

from . import net
from .models import Mailbox, Message
from .parse import MAX_REFERENCES, _address, clean

PER_USER_HOUR = 30
PER_MAILBOX_HOUR = 300
MAX_BODY = 100_000
MAX_RECIPIENTS = 20
SEND_DEADLINE = 60


def _throttle(mailbox: Mailbox, user) -> None:
    """Nur innerhalb von `_reserve` aufrufen - sonst zaehlen zwei zugleich dieselbe Zahl."""
    since = timezone.now() - timedelta(hours=1)
    sent = Message.objects.filter(direction=Message.OUTBOUND, created_at__gte=since)
    if user is not None and sent.filter(sent_by=user).count() >= PER_USER_HOUR:
        raise net.MailError(tr("Zu viele Mails in kurzer Zeit - bitte später noch einmal."))
    if sent.filter(mailbox=mailbox).count() >= PER_MAILBOX_HOUR:
        raise net.MailError(tr("Zu viele Mails aus diesem Postfach in kurzer Zeit - bitte später noch einmal."))


def _reserve(mailbox: Mailbox, user, fields: dict) -> Message:
    """
    Bremse pruefen und die Mail eintragen - in einer Transaktion, Konto und Postfach gesperrt: die naechste
    Antwort wartet, bis diese gezaehlt ist (PostgreSQL; SQLite schreibt ohnehin nacheinander).
    """
    with transaction.atomic():
        if getattr(user, "pk", None) is not None:
            list(get_user_model().objects.select_for_update().filter(pk=user.pk).values_list("pk", flat=True))
        list(Mailbox.objects.select_for_update().filter(pk=mailbox.pk).values_list("pk", flat=True))
        _throttle(mailbox, user)
        return Message.objects.create(mailbox=mailbox, company_id=mailbox.company_id, direction=Message.OUTBOUND,
                                      **fields)


def reply_subject(subject: str, tag: str = "") -> str:
    subject = clean(subject, 400) or tr("(ohne Betreff)")
    if not subject.lower().startswith(("re:", "aw:")):
        subject = f"Re: {subject}"
    if tag and tag not in subject:
        subject = f"{subject} {clean(tag, 60)}"
    return subject


def reply(original: Message, body: str, *, user=None, tag: str = "", to: list[str] | None = None) -> Message:
    """
    Antwort auf `original` an den Absender - an `Reply-To` nur, wenn es zur Domain des Absenders
    gehoert (`Message.reply_address`); `to` waehlt der Aufrufer. Die gesendete Mail.
    """
    from core.backend.platform.connections import get

    body = (body or "").strip()
    if not body:
        raise net.MailError(tr("Die Antwort ist leer."))
    if len(body) > MAX_BODY:
        raise net.MailError(tr("Die Antwort ist zu lang."))
    mailbox = original.mailbox
    if original.direction == Message.INBOUND:
        default = [original.reply_address]
    else:
        default = [r.get("addr", "") for r in original.to]
    recipients = [_address(a) for a in (to or default)][:MAX_RECIPIENTS]
    recipients = [a for a in recipients if a]
    if not recipients:
        raise net.MailError(tr("Die Mail hat keinen Absender, dem man antworten könnte."))
    acc = net.account(get(mailbox.connection_id, kind=net.KIND))
    if any(a == acc.address for a in recipients):
        raise net.MailError(tr("Das Postfach antwortet nicht an sich selbst."))
    references = [r for r in original.references.split() if r][-(MAX_REFERENCES - 1):]
    if original.message_id:
        references.append(original.message_id)
    domain = acc.address.rsplit("@", 1)[-1]
    message_id = make_msgid(domain=domain)
    subject = reply_subject(original.subject, tag)
    headers = {"Message-ID": message_id, "Auto-Submitted": "no"}
    if original.message_id:
        headers["In-Reply-To"] = original.message_id
    if references:
        headers["References"] = " ".join(references)
    try:
        email = EmailMessage(subject=subject, body=body, from_email=formataddr((acc.sender_name, acc.address)),
                             to=recipients, headers=headers)
        raw = email.message()
        raw = raw.as_bytes(policy=raw.policy.clone(linesep="\r\n"))
    except ValueError as error:
        raise net.MailError(tr("Betreff oder Empfänger enthalten ungültige Zeichen.")) from error
    # Erst eintragen (und dabei zaehlen), dann senden - scheitert das Senden, verschwindet der Eintrag.
    sent = _reserve(mailbox, user, {
        "message_id": message_id, "in_reply_to": original.message_id, "references": " ".join(references),
        "thread_key": original.thread_key, "subject": subject[:500], "from_name": acc.sender_name[:200],
        "from_addr": acc.address, "to": [{"name": "", "addr": a} for a in recipients], "date": timezone.now(),
        "text": body, "size": len(body), "sent_by": user if getattr(user, "is_authenticated", False) else None,
    })
    try:
        with net.Deadline(SEND_DEADLINE) as deadline:
            conn = net.connect_smtp(acc)
            try:
                conn.sendmail(acc.address, recipients, raw)
            except Exception as error:  # noqa: BLE001
                if deadline.expired:
                    raise net.MailError(tr("Der SMTP-Server antwortet nicht (Zeitlimit).")) from error
                raise net.MailError(tr("Der SMTP-Server hat die Mail nicht angenommen.")) from error
            finally:
                try:
                    conn.quit()
                except Exception:  # noqa: BLE001
                    pass
    except BaseException:
        Message.objects.filter(pk=sent.pk).delete()
        raise
    return sent
