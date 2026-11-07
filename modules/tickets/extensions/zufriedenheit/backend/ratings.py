"""
Zufriedenheit (`tickets.zufriedenheit`): nach „erledigt“ fragt die WebSuite den Kunden nach 1 bis 5 Sternen.

- **Wann:** das erste Mal, dass ein Ticket „erledigt“ wird (nicht nach „storniert“, nicht fuer Tickets, die
  ein anderes System spiegelt). Wieder geoeffnet und erneut erledigt fragt es nicht noch einmal.
- **Mail:** an den Kontakt des Tickets, sonst an den Portal-Zugang, der es anlegte - in dessen Sprache
  (`ticket_language`), mit Absender und Namen des Unternehmens. Nur mit Mailserver; ohne Adresse bleibt
  es bei der Frage im Portal.
- **Link:** `…/tickets/bewertung#<geheimnis>` - das Geheimnis steht hinter `#` und kommt so in kein
  Protokoll eines Servers; gespeichert ist nur sein Hash. Einmal, `VALID_DAYS` Tage.
- **Eine Mail statt zwei** (Kunden-Portal 0.6): bekommt der Empfaenger ohnehin die Mail „Status erledigt“
  des Portals, steht der Link darin (`done_mail_part`, angemeldet mit `register_done_mail_part`) - die
  eigene Mail entfaellt. Hat ein Zugang mit dieser Adresse die Frage abgeschaltet, geht keine.
- **Kennzahl:** jede Bewertung wird das Ereignis `tickets.rating.submitted` (KPI, Automationen) mit
  `score`, Nummer, Organisation und Unternehmen - der Kommentar nicht.
"""

import hashlib
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.backend.i18n import DEFAULT, override, tr
from core.backend.platform.access import digest, new_secret, public_url

from .models import TicketRating

logger = logging.getLogger(__name__)

MODULE = "tickets.zufriedenheit"
EVENT = "tickets.rating.submitted"
#: Herkuenfte, nach deren Tickets gefragt wird - die anderen spiegelt ein anderes System.
ASKED_SOURCES = ("", "mail", "webform")


class RatingError(ValueError):
    """Etwas an der Bewertung passt nicht - die Meldung sagt was (400)."""


def mail_ready() -> bool:
    return bool(getattr(settings, "MAIL_CONFIGURED", False))


def link_url(secret: str) -> str:
    return f"{public_url()}/tickets/bewertung#{secret}"


def recipient(ticket) -> tuple[str, str]:
    """
    Adresse und Vorname, an die die Frage geht - der Kontakt, sonst der Portal-Zugang, der es anlegte, beide
    nur, solange sie zur Organisation des Tickets gehoeren (Sicherheit: sonst erfuehre ein frueherer Kunde
    Nummer und Betreff eines Tickets, das inzwischen einer anderen Organisation gehoert; fuer den Kontakt
    Ticket 1.0).
    """
    from core.backend.platform.portal import portal_account

    contact = ticket.contact if ticket.contact_id else None
    if (contact is not None and ticket.organization_id and contact.organization_id == ticket.organization_id
            and (contact.email or "").strip()):
        return contact.email.strip(), contact.first_name
    author = ticket.user if ticket.user_id else None
    account = portal_account(author) if author is not None else None
    if (account is not None and ticket.organization_id and account.subject == str(ticket.organization_id)
            and author.is_active and (author.email or "").strip()):
        return author.email.strip(), author.first_name
    return "", ""


def _portal_covers(ticket, event, to: str) -> tuple[bool, bool]:
    """
    `(bekommt die Mail des Portals, will die Frage)` fuer diese Adresse - ohne Kunden-Portal `(False, True)`.
    """
    from modules.kundenportal.public import done_mail_addresses, mail_wanted

    if not to:
        return False, True
    covered = event is not None and to.lower() in done_mail_addresses(ticket, event)
    return covered, mail_wanted(to, ticket.organization_id, ticket.company_id, "rating")


def ask(ticket, event=None) -> TicketRating | None:
    """
    Die Frage anlegen (einmal je Ticket) und die Mail nach dem Speichern schicken - nicht, wenn der
    Empfaenger den Link in der Mail des Portals bekommt oder die Frage abgeschaltet hat.
    """
    if ticket.external_source not in ASKED_SOURCES:
        return None
    if TicketRating.objects.filter(ticket=ticket).exists():
        return None
    secret = new_secret()
    to, first_name = recipient(ticket)
    covered, wanted = _portal_covers(ticket, event, to)
    if covered or not wanted:
        to = ""
    try:
        with transaction.atomic():
            rating = TicketRating.objects.create(
                ticket=ticket, token_hash=digest(secret),
                expires_at=timezone.now() + timedelta(days=TicketRating.VALID_DAYS),
                sent_to=to if (to and mail_ready()) else "")
    except IntegrityError:  # gleichzeitig schon angelegt
        return None
    if rating.sent_to:
        transaction.on_commit(lambda: send(ticket.pk, to, first_name, secret))
    return rating


def send(ticket_id, to: str, first_name: str, secret: str) -> None:
    from core.backend.accounts.password_reset import greeting
    from core.backend.platform.models import Company
    from core.backend.platform.portal_brand import mail_label, mail_sender
    from modules.tickets.public import Ticket, ticket_language

    ticket = Ticket.objects.filter(pk=ticket_id).first()
    if ticket is None:
        return
    company = Company.objects.filter(pk=ticket.company_id).first() if ticket.company_id else None
    with override(ticket_language(ticket) or DEFAULT):
        lines = [
            greeting(first_name, fallback=tr("Guten Tag,")), "",
            tr("Ihr Anliegen {number} „{title}“ ist erledigt. Wie zufrieden waren Sie?",
               number=ticket.display_id, title=ticket.title), "",
            tr("Ein Klick genügt - 1 bis 5 Sterne, auf Wunsch ein Satz dazu:"), link_url(secret), "",
            tr("Der Link gilt einmal und {days} Tage.", days=TicketRating.VALID_DAYS), "", f"– {mail_label(company)}",
        ]
        subject = tr("Wie zufrieden waren Sie? {number}", number=ticket.display_id)
    try:
        EmailMessage(subject, "\n".join(lines), from_email=mail_sender(company), to=[to]).send()
    except Exception as error:  # eine Mail darf kein Ticket aufhalten
        logger.warning("Bewertungsmail zu %s nicht verschickt: %s", ticket_id, error)


def on_ticket_event(sender, ticket, event, **kwargs) -> None:
    """Das erste „erledigt“ fragt - nicht nach „storniert“ (der Kunde zog sein Anliegen zurueck)."""
    if event.kind != "status_change" or event.status_to != "done":
        return
    if ticket.events.filter(kind="cancelled").exists():
        return
    ask(ticket, event)


def done_mail_part(ticket_id, addresses: list[str]):
    """
    Der Link zur Bewertung in der Mail „Status erledigt“ des Kunden-Portals (`register_done_mail_part`).

    Nur fuer eine Frage, die gerade entstand und noch keine eigene Mail hatte (`sent_to` leer, mit Hash -
    nicht die einer frueheren Runde, nicht die aus dem Portal). Das Geheimnis entsteht hier neu (der alte
    Hash hatte keinen Link), gilt `VALID_DAYS` Tage und einmal - fuer alle Empfaenger derselbe Link, wer
    zuerst bewertet, hat bewertet. Gibt es die Frage noch nicht (das Portal war schneller als `ask`),
    entsteht sie hier - ohne eigene Mail, wenn der Empfaenger unter `addresses` ist.
    """
    from modules.tickets.public import Ticket

    ticket = Ticket.objects.filter(pk=ticket_id).first()
    if ticket is None or ticket.status != Ticket.DONE or ticket.external_source not in ASKED_SOURCES:
        return None
    if ticket.events.filter(kind="cancelled").exists():
        return None
    with transaction.atomic():
        rating = TicketRating.objects.select_for_update().filter(ticket=ticket).first()
        if rating is None:
            to, _ = recipient(ticket)
            if to and to.lower() not in {a.strip().lower() for a in addresses}:
                ask(ticket, None)  # der Empfaenger bekommt die Mail des Portals nicht: die eigene Mail
                return None
            try:
                with transaction.atomic():
                    rating = TicketRating.objects.create(
                        ticket=ticket, token_hash=digest(new_secret()),
                        expires_at=timezone.now() + timedelta(days=TicketRating.VALID_DAYS))
            except IntegrityError:
                return None
        if (rating is None or rating.rated_at is not None or rating.sent_to or not rating.token_hash
                or (rating.expires_at and rating.expires_at <= timezone.now())):
            return None
        secret = new_secret()
        rating.token_hash = digest(secret)
        rating.expires_at = timezone.now() + timedelta(days=TicketRating.VALID_DAYS)
        rating.sent_to = ", ".join(addresses)[:254]
        rating.save(update_fields=["token_hash", "expires_at", "sent_to"])
    link = link_url(secret)

    def lines() -> list[str]:
        return [tr("Wie zufrieden waren Sie? Ein Klick genügt - 1 bis 5 Sterne, auf Wunsch ein Satz dazu:"), link,
                tr("Der Link gilt einmal und {days} Tage.", days=TicketRating.VALID_DAYS)]

    return lines


def by_secret(secret: str) -> TicketRating | None:
    """Die offene Frage zu diesem Geheimnis - oder `None` (unbekannt, verbraucht, abgelaufen, Ticket weg)."""
    if not secret or len(secret) > 200:
        return None
    from modules.tickets.public import Ticket

    rating = TicketRating.objects.filter(token_hash=digest(secret)).first()
    if rating is None or not Ticket.objects.filter(pk=rating.ticket_id).exists():
        return None
    return rating


def state_of(rating: TicketRating | None) -> str:
    if rating is None:
        return "unknown"
    if rating.rated_at is not None:
        return "rated"
    if rating.expires_at and rating.expires_at <= timezone.now():
        return "expired"
    return "open"


def clean(score, comment) -> tuple[int, str]:
    if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
        raise RatingError(tr("Bitte 1 bis 5 Sterne wählen."))
    comment = str(comment or "").replace("\r\n", "\n").strip()
    if len(comment) > TicketRating.MAX_COMMENT:
        raise RatingError(tr("Höchstens {n} Zeichen.", n=TicketRating.MAX_COMMENT))
    return score, comment


def submit(rating_id, score, comment, *, via: str, user=None) -> TicketRating:
    """Bewerten - einmal; gesperrt, damit zwei gleichzeitige Klicks nicht beide zaehlen."""
    from core.backend.platform.events import emit
    from modules.tickets.public import Ticket

    score, comment = clean(score, comment)
    with transaction.atomic():
        rating = TicketRating.objects.select_for_update().filter(pk=rating_id).first()
        if rating is None or rating.rated_at is not None:
            raise RatingError(tr("Dieses Anliegen ist schon bewertet."))
        if via == TicketRating.MAIL and state_of(rating) != "open":
            raise RatingError(tr("Der Link gilt nicht mehr."))
        ticket = Ticket.objects.filter(pk=rating.ticket_id).select_related("organization").first()
        if ticket is None:
            raise RatingError(tr("Der Link gilt nicht mehr."))
        rating.score, rating.comment, rating.rated_at, rating.via = score, comment, timezone.now(), via
        rating.rated_by = user if via == TicketRating.PORTAL else None
        # Verbraucht: der Hash passt danach zu keinem Link mehr.
        rating.token_hash = ""
        rating.save()
        emit(EVENT, {"id": str(ticket.pk), "number": ticket.display_id, "score": score, "via": via,
                     "organization_id": str(ticket.organization_id or ""),
                     "organization_name": ticket.organization.name if ticket.organization_id else "",
                     "company_id": str(ticket.company_id), "commented": bool(comment)})
    return rating


def for_portal(ticket_id) -> TicketRating:
    """Die Frage fuer das Portal - angelegt, falls das Ticket erledigt ist und noch keine hat (ohne Mail)."""
    rating = TicketRating.objects.filter(ticket_id=ticket_id).first()
    if rating is not None:
        return rating
    try:
        with transaction.atomic():
            return TicketRating.objects.create(ticket_id=ticket_id, token_hash="", expires_at=None)
    except IntegrityError:
        return TicketRating.objects.get(ticket_id=ticket_id)


def throttle_key(prefix: str, value: str) -> str:
    return f"{prefix}:{hashlib.sha256(value.encode()).hexdigest()[:24]}"
