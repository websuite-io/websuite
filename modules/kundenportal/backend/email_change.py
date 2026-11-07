"""
E-Mail-Adresse im Portal ändern (Kunden-Portal 0.6) - kontoübernahme-relevant, darum so:

1. **Anfrage** (`request_change`): nur der Zugang selbst, nur mit Sitzung, **frisch angemeldet**
   (`require_recent_login` - ein offener Browser ändert die Adresse nicht), gebremst
   (`REQUEST_LIMIT` je Stunde und Zugang). Die Adresse ändert sich noch nicht.
2. **Bestätigung an die neue Adresse:** ein Link mit einem Geheimnis wie beim Anmeldelink des Core
   (`platform.access.new_secret`, 256 Bit; gespeichert nur sein SHA-256), einmal, `VALID_HOURS`
   Stunden. Das Geheimnis steht hinter `#` und kommt so in kein Protokoll eines Servers. Ist die Adresse
   schon vergeben (ein anderes Konto), geht **keine** Mail hinaus - die Antwort ist dieselbe, damit
   niemand erfährt, welche Adressen es gibt.
3. **Einlösen** (`confirm`): nur angemeldet als derselbe Zugang - wer den Link aus einem fremden
   Postfach hat, kommt damit nicht in das Konto. Erst jetzt ändert sich die Adresse (und der
   Benutzername, wenn er die alte Adresse war - die Anmeldung nimmt ihn zuerst); der Anmeldelink und
   offene Codes gelten nicht mehr (sie gingen an die alte Adresse), die anderen Sitzungen enden.
   Der zweite Faktor bleibt, wie er ist.
4. **Die alte Adresse wird informiert** - mit der neuen nur gekürzt (`mask`), damit eine Mail in
   falschen Händen sie nicht verrät.

Der Kontakt im CRM bleibt verknüpft (`PortalAccess.contact_id`); seine Adresse pflegt das Team. Jede
Änderung steht im Ereignisspeicher (`kundenportal.email.changed`, ohne Adressen).
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from core.backend.accounts import throttle
from core.backend.accounts.password_reset import greeting
from core.backend.i18n import override, recipient_language, tr
from core.backend.platform.access import digest, new_secret
from core.backend.platform.event_log import record
from core.backend.platform.portal import revoke_login_links
from core.backend.platform.portal_brand import mail_label, mail_sender, portal_base

from .models import EmailChange

logger = logging.getLogger(__name__)

MODULE = "kundenportal"
#: Anfragen je Zugang und Stunde.
REQUEST_LIMIT, REQUEST_WINDOW = 3, timedelta(hours=1)
#: Versuche, einen Link einzulösen, je Zugang und Stunde.
CONFIRM_LIMIT, CONFIRM_WINDOW = 10, timedelta(hours=1)


def mail_ready() -> bool:
    from django.conf import settings

    return bool(getattr(settings, "MAIL_CONFIGURED", False))


def mask(address: str) -> str:
    """`n•••@beispiel.de` - genug zum Wiedererkennen, nicht genug zum Mitlesen."""
    local, _, domain = (address or "").partition("@")
    return f"{local[:1]}•••@{domain}" if domain else "•••"


def pending(account) -> EmailChange | None:
    return (EmailChange.objects.filter(account=account, used_at__isnull=True, expires_at__gt=timezone.now())
            .order_by("-created_at").first())


def taken(address: str, user) -> bool:
    User = get_user_model()
    return (User.objects.filter(email__iexact=address).exclude(pk=user.pk).exists()
            or User.objects.filter(username__iexact=address).exclude(pk=user.pk).exists())


def clean_address(value) -> str:
    address = str(value or "").strip()
    if not address or len(address) > 254:
        raise HttpError(400, tr("Diese E-Mail-Adresse stimmt nicht."))
    try:
        validate_email(address)
    except ValidationError as error:
        raise HttpError(400, tr("Diese E-Mail-Adresse stimmt nicht.")) from error
    return address


def confirm_url(secret: str, company) -> str:
    return f"{portal_base(company)}/kundenportal/konto#email={secret}"


def request_change(account, value) -> EmailChange:
    """Die Anfrage - der Aufrufer hat Sitzung und frische Anmeldung geprüft."""
    user = account.user
    address = clean_address(value)
    if address.lower() == (user.email or "").strip().lower():
        raise HttpError(400, tr("Das ist schon Ihre Adresse."))
    if throttle.too_often(f"kundenportal-email:{user.pk}", REQUEST_LIMIT, REQUEST_WINDOW):
        raise HttpError(429, tr("Zu viele Anfragen. Bitte in einer Stunde noch einmal."))
    if not mail_ready():
        raise HttpError(400, tr("Gerade gehen keine Mails hinaus - bitte später noch einmal."))
    secret = new_secret()
    with transaction.atomic():
        EmailChange.objects.filter(account=account, used_at__isnull=True).delete()
        change = EmailChange.objects.create(account=account, new_email=address, token_hash=digest(secret),
                                            expires_at=timezone.now() + timedelta(hours=EmailChange.VALID_HOURS))
    if not taken(address, user):
        link = confirm_url(secret, account.company)
        transaction.on_commit(lambda: _send_confirmation(user, address, link, account.company))
    record("kundenportal.email.requested", source=MODULE, subject_type="auth.user", subject_id=user.pk, actor=user,
           company=str(account.company_id))
    return change


def cancel(account) -> None:
    EmailChange.objects.filter(account=account, used_at__isnull=True).delete()


def confirm(request, account, secret) -> str:
    """Den Link einlösen - nur als derselbe Zugang. Gibt die neue Adresse zurück."""
    user = account.user
    secret = str(secret or "").strip()
    if throttle.too_often(f"kundenportal-email-confirm:{user.pk}", CONFIRM_LIMIT, CONFIRM_WINDOW):
        raise HttpError(429, tr("Zu viele Versuche. Bitte in einer Stunde noch einmal."))
    invalid = HttpError(400, tr("Der Link gilt nicht mehr - bitte die Änderung noch einmal anfordern."))
    if not secret or len(secret) > 200:
        raise invalid
    with transaction.atomic():
        change = EmailChange.objects.select_for_update().filter(token_hash=digest(secret)).first()
        if (change is None or change.account_id != account.pk or change.used_at is not None
                or change.expires_at <= timezone.now()):
            raise invalid
        User = get_user_model()
        locked = User.objects.select_for_update().get(pk=user.pk)
        if taken(change.new_email, locked):
            raise invalid
        old = locked.email
        fields = ["email"]
        if old and locked.username.lower().startswith(old.strip().lower()):
            # Der Benutzername war die alte Adresse (`accounts.free_username`) - die Anmeldung sucht ihn zuerst.
            from .accounts import free_username

            locked.username = free_username(change.new_email)
            fields.append("username")
        locked.email = change.new_email
        locked.save(update_fields=fields)
        change.used_at = timezone.now()
        change.save(update_fields=["used_at"])
        EmailChange.objects.filter(account=account, used_at__isnull=True).delete()
        # Der Anmeldelink und offene Codes gingen an die alte Adresse - sie gelten nicht mehr.
        revoke_login_links(locked)
    from .activity import end_sessions

    end_sessions(locked, keep=request.session.session_key)
    user.email, user.username = locked.email, locked.username
    record("kundenportal.email.changed", source=MODULE, subject_type="auth.user", subject_id=user.pk, actor=user,
           company=str(account.company_id))
    if old:
        transaction.on_commit(lambda: _send_notice(locked, old, change.new_email, account.company))
    return change.new_email


def _send(to: str, subject: str, lines: list[str], company) -> None:
    try:
        EmailMessage(subject, "\n".join(lines), from_email=mail_sender(company), to=[to]).send()
    except Exception as error:  # noqa: BLE001 - eine Mail darf nichts aufhalten
        logger.warning("Mail zur Adressänderung nicht verschickt: %s", error)


def _send_confirmation(user, address: str, link: str, company) -> None:
    name = mail_label(company)
    with override(recipient_language(user)):
        _send(address, tr("Neue E-Mail-Adresse bestätigen - {name}", name=name), [
            greeting(user.first_name, fallback=tr("Guten Tag,")), "",
            tr("Sie möchten Ihre E-Mail-Adresse im Portal von {name} auf diese Adresse ändern. Bitte bestätigen "
               "Sie das mit diesem Link - Sie müssen dafür im Portal angemeldet sein:", name=name),
            link, "", tr("Der Link gilt einmal und {hours} Stunden. Waren Sie das nicht, ignorieren Sie diese Mail.",
                         hours=EmailChange.VALID_HOURS), "", f"– {name}"], company)


def _send_notice(user, old: str, new: str, company) -> None:
    name = mail_label(company)
    with override(recipient_language(user)):
        _send(old, tr("Ihre E-Mail-Adresse wurde geändert - {name}", name=name), [
            greeting(user.first_name, fallback=tr("Guten Tag,")), "",
            tr("die E-Mail-Adresse Ihres Zugangs zum Portal von {name} ist jetzt {address}. Mails des Portals "
               "gehen ab sofort dorthin.", name=name, address=mask(new)), "",
            tr("Waren Sie das nicht, melden Sie sich bitte sofort bei uns."), "", f"– {name}"], company)
