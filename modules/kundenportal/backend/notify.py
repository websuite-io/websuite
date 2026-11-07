"""
Mails des Kunden-Portals (0.2) - wer wann von einem Ticket erfährt.

Hört auf `ticket_event_created` aus `modules/tickets/public/`:

- **An die Kunden** der Organisation (aktive Zugänge mit E-Mail, die das Anliegen nach ihren Rechten
  sehen - 0.5; jede Mail einzeln - niemand sieht die Adressen der anderen): wenn das Team öffentlich antwortet oder das Ticket auf
  „wartet“ oder „erledigt“ setzt. Nummer, Betreff, Link - **nicht** der Text der Antwort.
- **An das Team:** wenn ein Kunde ein Anliegen eröffnet oder antwortet. An die zugeteilte Person,
  sonst an alle Admins mit E-Mail; mit Text, weil das Team ihn ohnehin lesen darf.

**Unternehmen** (Core 1.3.5, Stufe 4): an die Kunden geht eine Mail nur an Zugänge des Unternehmens,
dem das Anliegen gehört - mit dessen Portal-Adresse im Link, dessen Absender und dessen Namen.

Verschickt erst nach dem Speichern (`on_commit`), und nur mit SMTP-Server. Eine kaputte Mail
wird geloggt; das Ticket bleibt, wie es ist.

**Benachrichtigungen einstellen** (0.6): jeder Zugang schaltet ab, was er nicht will - Antworten des
Teams (`notify_replies`), Status „wartet“/„erledigt“ (`notify_status`), die Frage nach der
Zufriedenheit (`notify_rating`, nur mit `tickets.zufriedenheit`). Die Mails an das Team betrifft das nicht.

**Eine Mail beim Erledigen** (0.6): ist `tickets.zufriedenheit` an, kaeme beim Erledigen durch das Team
„Status erledigt“ vom Portal und die Frage nach der Zufriedenheit von der Erweiterung - zwei Mails. Die
Erweiterung meldet darum einen Teil der Mail „erledigt“ an (`register_done_mail_part`): den Link zur
Bewertung. Sie schickt ihre eigene Mail nur noch, wenn der Empfaenger die des Portals nicht bekommt
(`done_mail_addresses`), und nie an einen Zugang, der die Frage abgeschaltet hat (`mail_wanted`).
"""

import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage
from django.db import transaction

from core.backend.accounts.password_reset import greeting
from core.backend.i18n import override, recipient_language, tr
from core.backend.platform.access import public_url
from core.backend.platform.models import Company, PortalAccount
from core.backend.platform.portal_brand import mail_label, mail_sender, portal_base
from modules.tickets.public import ticket_summary

from .access import account_sees_ticket

logger = logging.getLogger(__name__)

MODULE = "kundenportal"


def status_label(status: str) -> str:
    """Der Status, wie ihn der Kunde liest - in der Sprache, die gerade gilt."""
    return {"open": tr("Offen"), "in_progress": tr("In Bearbeitung"), "waiting": tr("Wartet auf Sie"),
            "done": tr("Erledigt")}.get(status, status)


def mail_ready() -> bool:
    return bool(getattr(settings, "MAIL_CONFIGURED", False))


def product_name() -> str:
    return getattr(getattr(settings, "PRODUCT", None), "label", "") or "modulstack.app"


#: Die Arten von Mails an Kunden - je eine Spalte `notify_<art>` in `PortalAccess`.
KINDS = ("replies", "status", "rating")


def _accounts(organization_id, company_id=None):
    accounts = PortalAccount.objects.select_related("user", "kundenportal_access").filter(
        module=MODULE, subject=str(organization_id), user__is_active=True
    ).exclude(user__email="")
    if company_id:
        accounts = accounts.filter(company_id=company_id)
    return accounts


def wants(account: PortalAccount, kind: str) -> bool:
    """Will dieser Zugang Mails dieser Art? Ohne Zeile der Rechte (am Modul vorbei angelegt): ja."""
    access = getattr(account, "kundenportal_access", None)
    if access is None:
        return True
    if kind in _MAIL_KINDS:
        return (access.notify_more or {}).get(kind) is not False
    return kind not in KINDS or bool(getattr(access, f"notify_{kind}", True))


# --- Mails von Erweiterungen (Bausteine im Portal, 30.10.2026) ---------------------------

#: Kennung der Mail -> Modul, das sie anmeldet. Die Kennung ist die der Erweiterung (`kundenportal.bausteine`).
_MAIL_KINDS: dict[str, str] = {}


def register_mail_kind(kind: str, *, module: str) -> None:
    """
    Eine Art Mail an Kunden, die eine Erweiterung schickt - jeder Zugang schaltet sie unter „Benachrichtigungen“
    ab (`notify_more`). Den Namen des Schalters bringt die Erweiterung mit (`<kind>.mail`, `<kind>.mailHint` in
    ihren Texten). Gilt nur, solange `module` eingeschaltet ist („aus heisst aus“).
    """
    _MAIL_KINDS[kind] = module


def mail_kinds() -> list[str]:
    """Die angemeldeten Arten, deren Modul an ist - die Schalter auf der Kontoseite."""
    from core.backend.registry.state import is_enabled

    return [kind for kind, module in _MAIL_KINDS.items() if is_enabled(module)]


def mail_customers(organization_id, company_id, *, kind: str, path: str, subject, text, sees=None) -> int:
    """
    Eine Mail an die Zugaenge einer Organisation - der Baustein fuer Mails, die Erweiterungen schicken, wie die
    zu Anliegen: aktive Zugaenge mit E-Mail dieses Unternehmens, die die Art `kind` nicht abgeschaltet haben und
    (mit `sees(scope)`) sehen, worum es geht; jede Mail einzeln, in der Sprache des Empfaengers (`subject()`,
    `text()`), mit Absender, Namen und Portal-Adresse des Unternehmens und dem Link auf `path`. Ohne Mailserver
    oder mit abgeschaltetem `kind` geht nichts. Gibt zurueck, an wie viele Zugaenge sie ging. Eine Bremse setzt
    der Aufrufer - er weiss, was zu oft waere.
    """
    from .access import scope_of

    if not mail_ready() or not organization_id or not company_id or kind not in mail_kinds():
        return 0
    company = Company.objects.filter(pk=company_id).first()
    link = f"{portal_base(company)}{path}"
    name, sender = mail_label(company), mail_sender(company)
    count = 0
    for account in _recipients(organization_id, None, company_id, kind=kind):
        if sees is not None and not sees(scope_of(account)):
            continue
        user = account.user
        with override(recipient_language(user)):
            lines = [greeting(user.first_name, fallback=tr("Guten Tag,")), "", text(), "",
                     tr("Hier geht es weiter:"), link, "", f"– {name}"]
            send(user.email, subject(), lines, sender=sender)
        count += 1
    return count


def customers_of(organization_id, ticket_id=None, company_id=None, *, kind: str = "") -> list:
    """
    Die aktiven Zugänge mit E-Mail - mit `ticket_id` nur die, die das Anliegen nach ihren Rechten sehen (0.5),
    mit `company_id` nur die dieses Unternehmens (Stufe 4), mit `kind` nur die, die solche Mails wollen (0.6).
    """
    return [a.user for a in _recipients(organization_id, ticket_id, company_id, kind=kind)]


def _recipients(organization_id, ticket_id=None, company_id=None, *, kind: str = "") -> list[PortalAccount]:
    return [a for a in _accounts(organization_id, company_id)
            if (not kind or wants(a, kind)) and (ticket_id is None or account_sees_ticket(a, ticket_id))]


# --- Teile der Mail „erledigt“ (0.6) -------------------------------------------------

_DONE_PARTS: list[tuple[object, str]] = []


def register_done_mail_part(provider, *, module: str) -> None:
    """
    Ein Teil der Mail „Status erledigt“ an die Kunden - etwa der Link zur Bewertung
    (`tickets.zufriedenheit`). `provider(ticket_id, addresses)` wird einmal je Mail-Runde gerufen
    (`addresses`: die Empfaenger, die Fragen nach der Zufriedenheit wollen) und gibt `None` oder eine
    Funktion zurueck, die je Empfaenger in dessen Sprache die Zeilen liefert. Gilt nur, solange
    `module` eingeschaltet ist.
    """
    _DONE_PARTS[:] = [(p, m) for p, m in _DONE_PARTS if m != module]
    _DONE_PARTS.append((provider, module))


def done_parts() -> list:
    from core.backend.registry.state import is_enabled

    return [provider for provider, module in _DONE_PARTS if is_enabled(module)]


def done_mail_addresses(ticket, event) -> set[str]:
    """
    An welche Adressen (klein geschrieben) geht zu diesem Ereignis die Mail „Status erledigt“ des Portals?
    Leer, wenn keine geht - ohne Mailserver, ohne Organisation, wenn der Kunde selbst erledigt hat.
    Fuer `tickets.zufriedenheit`: wer sie bekommt, bekommt den Link darin statt einer zweiten Mail.
    """
    from core.backend.registry.state import is_enabled

    if (not is_enabled(MODULE) or not mail_ready() or not getattr(ticket, "organization_id", None)
            or event.kind != "status_change" or event.status_to != "done" or event.from_customer):
        return set()
    return {u.email.strip().lower() for u in
            customers_of(ticket.organization_id, str(ticket.pk), company_id=ticket.company_id, kind="status")}


def mail_wanted(email: str, organization_id, company_id, kind: str) -> bool:
    """
    Darf eine Mail dieser Art an diese Adresse gehen? Nein, wenn ein Zugang der Organisation mit dieser
    Adresse sie abgeschaltet hat (0.6) - fuer Mails, die eine Erweiterung selbst schickt.
    """
    from core.backend.registry.state import is_enabled

    address = (email or "").strip()
    if not is_enabled(MODULE) or not address or not organization_id:
        return True
    accounts = _accounts(organization_id, company_id).filter(user__email__iexact=address)
    return all(wants(a, kind) for a in accounts)


def team_for(ticket: dict) -> list:
    User = get_user_model()
    team = User.objects.filter(is_active=True, portal_account__isnull=True).exclude(email="")
    if ticket["assigned_to_id"]:
        assigned = list(team.filter(pk=ticket["assigned_to_id"]))
        if assigned:
            return assigned
    return list(team.filter(is_staff=True))


def send(to: str, subject: str, lines: list[str], *, sender: str | None = None) -> None:
    try:
        EmailMessage(subject, "\n".join(lines), from_email=sender, to=[to]).send()
    except Exception as error:  # eine Mail darf kein Ticket verlieren
        logger.warning("Mail an %s nicht verschickt: %s", to, error)


def to_customers(ticket: dict, what, *, kind: str = "", done: bool = False) -> None:
    """
    `what` gibt den Anlass als Text zurueck - gerufen in der Sprache jedes Empfaengers. `kind`: welche
    Einstellung die Mail abschaltet (0.6); `done`: die Mail „erledigt“ - mit den Teilen der Erweiterungen.
    """
    company = Company.objects.filter(pk=ticket.get("company_id")).first() if ticket.get("company_id") else None
    link = f"{portal_base(company)}/kundenportal/ticket/{ticket['id']}"
    name, sender = mail_label(company), mail_sender(company)
    accounts = _recipients(ticket["organization_id"], ticket["id"], ticket.get("company_id"), kind=kind)
    parts = []
    if done:
        rating = [a.user.email for a in accounts if wants(a, "rating")]
        for provider in done_parts() if rating else []:
            try:
                part = provider(str(ticket["id"]), rating)
            except Exception:  # noqa: BLE001 - ein Teil darf die Mail nicht aufhalten
                logger.exception("Teil der Mail zu %s nicht erzeugt", ticket["id"])
                part = None
            if part is not None:
                parts.append(part)
    for account in accounts:
        user = account.user
        with override(recipient_language(user)):
            lines = [greeting(user.first_name, fallback=tr("Guten Tag,")), "",
                     tr("zu Ihrem Anliegen {number} „{title}“ gibt es Neues: {what}.",
                        number=ticket["number"], title=ticket["title"], what=what()),
                     "", tr("Hier lesen und antworten Sie:"), link]
            if wants(account, "rating"):
                for part in parts:
                    lines += ["", *part()]
            send(user.email, f"{ticket['number']}: {ticket['title']}", lines + ["", f"– {name}"], sender=sender)


def to_team(ticket: dict, what, body: str) -> None:
    """Wie `to_customers` - `what` in der Sprache jedes Empfaengers."""
    link = f"{public_url()}/tickets/ticket/{ticket['id']}"
    for user in team_for(ticket):
        with override(recipient_language(user)):
            lines = [f"{what()}: {ticket['number']} „{ticket['title']}“", ""]
            if body:
                lines += [body, ""]
            send(user.email, f"[{ticket['number']}] {what()}", lines + [link])


def on_ticket_event(sender, ticket, event, **kwargs):
    if not mail_ready() or not ticket.organization_id:
        return
    summary = ticket_summary(ticket)
    if event.from_customer:
        if event.kind == "created":
            job = lambda: to_team(summary, lambda: tr("Neues Anliegen eines Kunden"), ticket.description)  # noqa: E731
        elif event.kind == "comment":
            job = lambda: to_team(summary, lambda: tr("Antwort eines Kunden"), event.body)  # noqa: E731
        elif event.kind == "cancelled":
            job = lambda: to_team(summary, lambda: tr("Ein Kunde hat sein Anliegen storniert"), "")  # noqa: E731
        elif event.kind == "status_change" and event.status_to == "done" and not ticket.events.filter(kind="cancelled").exists():
            job = lambda: to_team(summary, lambda: tr("Ein Kunde hat sein Anliegen als erledigt markiert"), "")  # noqa: E731
        else:
            return
    elif event.kind == "comment" and event.public:
        job = lambda: to_customers(summary, lambda: tr("eine Antwort des Teams"), kind="replies")  # noqa: E731
    elif event.kind == "status_change" and event.status_to in ("waiting", "done"):
        job = lambda: to_customers(summary, lambda: tr("Status „{status}“", status=status_label(event.status_to)),  # noqa: E731
                                   kind="status", done=event.status_to == "done")
    else:
        return
    transaction.on_commit(job)
