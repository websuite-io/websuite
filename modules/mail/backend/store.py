"""
Mails speichern und abholen.

**Abholen** (`fetch_mailbox`, per Zeitplan `mail.fetch`): je Postfach die neuen Mails nach UID, nie
mehr als `MAX_PER_RUN` je Lauf. Wechselt `UIDVALIDITY` (der Server hat neu nummeriert), beginnt die
Zaehlung neu; schon gespeicherte Mails erkennt die Message-ID. Am Server wird nichts geloescht; mit
`mark_seen` wird eine Mail dort als gelesen markiert, sonst holt der Abruf mit `BODY.PEEK`.

**Grenzen:** ein Abruf dauert hoechstens `FETCH_DEADLINE` Sekunden, alles zusammen (`net.Deadline`) - was
danach kommt, holt der naechste Lauf. Je Postfach und Tag holt er hoechstens `Mailbox.max_bytes_per_day`
Bytes; ist die Grenze erreicht, bleibt der Rest am Server und kommt am naechsten Tag (der Stand des Postfachs
sagt es).

**Thread:** eine Mail gehoert zu der Unterhaltung, auf die ihr `In-Reply-To` oder eine ihrer
`References` zeigt (im selben Postfach); sonst beginnt sie eine eigene (`thread_key` = ihre Message-ID).
"""

from __future__ import annotations

import logging
import re
import uuid

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from core.backend.i18n import tr

from . import files, net
from .events import mail_received
from .models import Mailbox, Message
from .parse import ParsedMail, parse

log = logging.getLogger(__name__)

#: Hoechstens so viele Mails je Postfach und Lauf - der Rest kommt beim naechsten.
MAX_PER_RUN = 50
#: Hoechstens so viele Postfaecher je Lauf.
MAX_MAILBOXES = 50
#: So oft versucht der Abruf eine Mail, die der Server nicht liefert - dann wird sie uebersprungen.
MAX_FETCH_ATTEMPTS = 3
#: So lange darf ein Abruf eines Postfachs dauern (Sekunden) - unter der Frist von gunicorn (120 s), damit
#: „Jetzt abrufen“ eine Antwort bekommt.
FETCH_DEADLINE = 90
_UID = re.compile(rb"UID (\d+)")
_SIZE = re.compile(rb"RFC822\.SIZE (\d+)")


def thread_for(mailbox: Mailbox, parsed: ParsedMail) -> str:
    """Die Unterhaltung: die der Mail, auf die sie antwortet, sonst ihre eigene Kennung."""
    wanted = [i for i in [parsed.in_reply_to, *reversed(parsed.references)] if i]
    if wanted:
        found = (Message.objects.filter(mailbox=mailbox, message_id__in=wanted).order_by("created_at")
                 .values_list("thread_key", flat=True).first())
        if found:
            return found
        # Die erste Mail der Unterhaltung kam vielleicht nie hier an - dann zaehlt der Anfang der Kette.
        if parsed.references:
            known = Message.objects.filter(mailbox=mailbox, thread_key=parsed.references[0]).exists()
            if known:
                return parsed.references[0]
    return parsed.message_id or f"<{uuid.uuid4().hex}@mail.local>"


def ingest(mailbox: Mailbox, raw: bytes, *, uid: int | None = None, uidvalidity: int | None = None,
           announce: bool = True) -> Message | None:
    """Eine empfangene Mail speichern - `None`, wenn sie schon da ist."""
    from .htmlview import sanitize
    from .parse import authserv_ids

    parsed = parse(raw, timezone.now(), trusted_ids=authserv_ids(mailbox.authserv_id))
    if parsed.message_id and Message.objects.filter(mailbox=mailbox, direction=Message.INBOUND,
                                                    message_id=parsed.message_id).exists():
        return None
    try:
        with transaction.atomic():
            message = Message.objects.create(
                mailbox=mailbox, company_id=mailbox.company_id, direction=Message.INBOUND, uid=uid,
                uidvalidity=uidvalidity, message_id=parsed.message_id, in_reply_to=parsed.in_reply_to,
                references=" ".join(parsed.references), thread_key=thread_for(mailbox, parsed)[:500],
                subject=parsed.subject, from_name=parsed.from_name, from_addr=parsed.from_addr,
                reply_to=parsed.reply_to, to=parsed.to, cc=parsed.cc, date=parsed.date or timezone.now(),
                text=parsed.text, html=sanitize(parsed.html), from_html=parsed.from_html, truncated=parsed.truncated,
                automatic=parsed.automatic, sender_check=parsed.sender_check, size=parsed.size,
            )
            for attachment in parsed.attachments:
                files.store(message, attachment.name, attachment.content)
    except IntegrityError:
        return None  # dieselbe UID kam doppelt
    if announce:
        from .summary import message_summary

        summary = message_summary(message)
        transaction.on_commit(lambda: _announce(summary))
    return message


def _announce(summary: dict) -> None:
    for receiver, result in mail_received.send_robust(sender=Message, message=summary):
        if isinstance(result, Exception):
            log.warning("Empfaenger von mail_received gescheitert: %s", receiver, exc_info=result)


def _uids(conn, since: int) -> list[int]:
    status, data = conn.uid("SEARCH", None, f"UID {since + 1}:*")
    if status != "OK" or not data:
        return []
    found = []
    for chunk in data:
        for item in (chunk or b"").split():
            if item.isdigit() and int(item) > since:
                found.append(int(item))
    return sorted(set(found))


def _uidvalidity(conn) -> int | None:
    try:
        status, data = conn.response("UIDVALIDITY")
    except Exception:  # noqa: BLE001
        return None
    try:
        return int((data or [None])[0])
    except (TypeError, ValueError):
        return None


def _size(conn, uid: int) -> int:
    """Wie gross der Server die Mail nennt (`RFC822.SIZE`) - 0, wenn er es nicht sagt."""
    status, data = conn.uid("FETCH", str(uid), "(RFC822.SIZE)")
    if status == "OK":
        for item in data or []:
            raw = item[0] if isinstance(item, tuple) else item
            match = _SIZE.search(raw or b"")
            if match:
                return int(match.group(1))
    return 0


def stored_today(mailbox: Mailbox) -> int:
    """So viele Bytes hat der Abruf dieses Postfach heute (seit Mitternacht, Ortszeit) geholt."""
    midnight = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    total = (Message.objects.filter(mailbox=mailbox, direction=Message.INBOUND, created_at__gte=midnight)
             .aggregate(total=Sum("size"))["total"])
    return int(total or 0)


def _fetch_one(conn, uid: int, *, mark_seen: bool, size: int | None = None) -> bytes | None:
    """Die Mail mit dieser UID - zu grosse nur bis `MAX_RAW` (der Rest fehlt, die Mail sagt es)."""
    from .parse import MAX_RAW

    if size is None:
        size = _size(conn, uid)
    part = "BODY[]" if mark_seen else "BODY.PEEK[]"
    if size > MAX_RAW:
        part = f"{part}<0.{MAX_RAW}>"
    status, data = conn.uid("FETCH", str(uid), f"({part})")
    if status != "OK":
        return None
    for item in data or []:
        if isinstance(item, tuple) and len(item) >= 2 and isinstance(item[1], bytes):
            return item[1]
    return None


def fetch_mailbox(mailbox: Mailbox, *, limit: int = MAX_PER_RUN) -> int:
    """Neue Mails eines Postfachs holen - die Zahl der neuen. Fehler stehen am Postfach."""
    from core.backend.platform.connections import get

    from .parse import MAX_RAW

    new = 0
    mailbox.refresh_from_db(fields=["uidvalidity", "last_uid", "folder", "mark_seen", "connection_id", "stuck_uid",
                                    "stuck_attempts", "max_bytes_per_day", "authserv_id"])
    deadline = net.Deadline(FETCH_DEADLINE)
    try:
        with deadline:
            acc = net.account(get(mailbox.connection_id, kind=net.KIND))
            conn = net.connect_imap(acc)
            try:
                status, _ = conn.select(_quote(mailbox.folder), readonly=not mailbox.mark_seen)
                if status != "OK":
                    raise net.MailError(tr("Den Ordner {folder} gibt es nicht.", folder=mailbox.folder))
                validity = _uidvalidity(conn)
                same = validity is not None and validity == mailbox.uidvalidity
                since = mailbox.last_uid if same else 0
                stuck_uid, stuck_attempts = (mailbox.stuck_uid, mailbox.stuck_attempts) if same else (None, 0)
                used = stored_today(mailbox)
                notice = ""
                for uid in _uids(conn, since)[:limit]:
                    if deadline.expired:
                        # Die Frist ist um - der Rest kommt beim naechsten Lauf.
                        notice = tr("Der Abruf hat die Zeitgrenze erreicht - der Rest kommt beim nächsten Lauf.")
                        break
                    if stuck_uid == uid and stuck_attempts >= MAX_FETCH_ATTEMPTS:
                        # Zuletzt mitten im Einlesen gescheitert (etwa der Prozess beendet): nicht noch einmal.
                        log.warning("Postfach %s: Mail UID %s nach %s Versuchen uebersprungen", mailbox.pk, uid,
                                    stuck_attempts)
                        stuck_uid, stuck_attempts = None, 0
                        since = uid
                        continue
                    size = _size(conn, uid)
                    if used and used + min(size, MAX_RAW) > mailbox.max_bytes_per_day:
                        # Die Grenze des Tages: die Mail bleibt am Server, `since` davor - morgen geht es weiter.
                        # (Die erste Mail des Tages kommt immer - sonst hinge eine grosse Mail fuer immer fest.)
                        notice = tr("Die Grenze von {mb} MB für heute ist erreicht - der Rest kommt morgen.",
                                    mb=mailbox.max_bytes_per_day // (1024 * 1024))
                        log.warning("Postfach %s: Grenze je Tag erreicht (%s Bytes)", mailbox.pk, used)
                        break
                    raw = _fetch_one(conn, uid, mark_seen=mailbox.mark_seen, size=size)
                    if raw is None:
                        # Nicht geliefert: `since` bleibt davor, der naechste Lauf versucht es wieder -
                        # nach `MAX_FETCH_ATTEMPTS` Versuchen wird die Mail uebersprungen.
                        attempts = stuck_attempts + 1 if stuck_uid == uid else 1
                        if attempts < MAX_FETCH_ATTEMPTS:
                            stuck_uid, stuck_attempts = uid, attempts
                            break
                        log.warning("Postfach %s: Mail UID %s nach %s Versuchen uebersprungen", mailbox.pk, uid,
                                    attempts)
                        stuck_uid, stuck_attempts = None, 0
                        since = uid
                        continue
                    # Vor dem Einlesen festhalten, dass diese Mail dran ist: endet der Prozess dabei (zu viel
                    # Speicher, Zeit), zaehlt es als Versuch - sonst hinge das Postfach fuer immer an ihr.
                    attempts = stuck_attempts + 1 if stuck_uid == uid else 1
                    Mailbox.objects.filter(pk=mailbox.pk).update(uidvalidity=validity, last_uid=since,
                                                                 stuck_uid=uid, stuck_attempts=attempts)
                    used += len(raw)
                    if ingest(mailbox, raw, uid=uid, uidvalidity=validity) is not None:
                        new += 1
                    if stuck_uid == uid:
                        stuck_uid, stuck_attempts = None, 0
                    since = uid
                Mailbox.objects.filter(pk=mailbox.pk).update(
                    uidvalidity=validity, last_uid=since, last_fetch_at=timezone.now(), last_fetch_ok=not notice,
                    last_error=notice[:300], stuck_uid=stuck_uid, stuck_attempts=stuck_attempts)
            finally:
                try:
                    conn.logout()
                except Exception:  # noqa: BLE001
                    pass
    except Exception as error:  # noqa: BLE001 - ein Postfach haelt die anderen nicht auf
        if deadline.expired:
            # Ein Server, der zu langsam liefert: die Frist hat die Verbindung beendet.
            detail = tr("Der Abruf hat die Zeitgrenze erreicht - der Rest kommt beim nächsten Lauf.")
        elif isinstance(error, net.MailError):
            detail = str(error)
        else:
            detail = tr("Abruf gescheitert ({name}).", name=error.__class__.__name__)
            log.exception("Abruf von Postfach %s", mailbox.pk)
        Mailbox.objects.filter(pk=mailbox.pk).update(last_fetch_at=timezone.now(), last_fetch_ok=False,
                                                     last_error=detail[:300])
        raise net.MailError(detail) from error
    return new


def _quote(folder: str) -> str:
    """Ein Ordnername fuer IMAP - in Anfuehrungszeichen, ohne Steuerzeichen."""
    name = re.sub(r"[\x00-\x1f\x7f\"\\]", "", folder or "INBOX")[:200] or "INBOX"
    return f'"{name}"'


def run() -> str:
    """Der Zeitplan `mail.fetch`: alle aktiven Postfaecher."""
    total, failed = 0, 0
    for mailbox in Mailbox.objects.filter(active=True)[:MAX_MAILBOXES]:
        try:
            total += fetch_mailbox(mailbox)
        except net.MailError:
            failed += 1
    text = tr("{count} neue Mails.", count=total)
    if failed:
        text += " " + tr("{count} Postfächer mit Fehler.", count=failed)
    return text

