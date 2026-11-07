"""
Passwort vergessen - und dieselbe Mail als Einladung (Core 1.3).

Für jedes **lokale** Konto mit E-Mail-Adresse: wer sein Passwort vergessen hat, bekommt einen
Link, mit dem er ein neues setzt. Konten aus OIDC haben hier kein Passwort und bekommen nichts.

- Der Link trägt Djangos `default_token_generator`: gültig `PASSWORD_RESET_TIMEOUT` (3 Tage),
  verbraucht, sobald das Passwort wechselt (das Token hängt am Hash des Passworts).
- Die Antwort auf eine Anfrage ist immer dieselbe: niemand erfährt so, ob es ein Konto gibt.
- Höchstens ein Link je Konto in `COOLDOWN` Sekunden - sonst liesse sich ein Postfach fluten; je
  Adresse höchstens `IP_LIMIT` Anfragen im Fenster (`throttle.too_often`).
- Gesendet wird nach der Antwort (`in_background`): die Antwort dauert gleich lang, ob es das Konto
  gibt oder nicht.
- Ohne SMTP-Server (`MAIL_CONFIGURED`) gibt es das alles nicht.
- Namen in Mails (Anrede) gehen durch `mail_name`: ein Name, den jemand selbst eingibt, soll in einer
  Mail von uns nie wie ein Link oder eine Aufforderung aussehen. Fuer alle Mails, die einen Namen
  nennen - auch die der Module.
"""

import logging
import re
import threading
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.db.models import Q
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from core.backend.i18n import override, recipient_language, tr

logger = logging.getLogger(__name__)

COOLDOWN = 120
#: So viele Anfragen „Passwort vergessen“ je Adresse im Fenster - mehr braucht kein Mensch.
IP_LIMIT, IP_WINDOW = 10, timedelta(minutes=15)
#: So lang wird ein Name in einer Mail hoechstens.
MAIL_NAME_LENGTH = 40
#: Was wie eine Adresse aussieht: mit Schema, mit `www.`, mit `@` oder ein Name mit Endung (`evil.example`).
_ADDRESS = re.compile(r"\S*(?:://|www\.|@)\S*|\S*[\w-]\.[a-z]{2,}\b\S*", re.IGNORECASE)
_NOT_IN_NAMES = re.compile(r"[\x00-\x1f\x7f-\x9f:/\\<>\[\](){}|]")


def mail_name(value) -> str:
    """
    Ein Name als kurzer, reiner Text fuer eine Mail: ohne Adressen und ohne Zeichen, aus denen sich
    eine bauen liesse (`:`, `/` …), Leerraum zusammengefasst, hoechstens `MAIL_NAME_LENGTH` Zeichen.
    Leer, wenn nichts bleibt - dann gruesst die Mail ohne Namen.
    """
    text = _ADDRESS.sub(" ", str(value or ""))
    text = _NOT_IN_NAMES.sub(" ", text)
    text = " ".join(text.split())
    return text[:MAIL_NAME_LENGTH].rstrip()


def greeting(first_name, *, fallback: str | None = None) -> str:
    """
    Die Anrede einer Mail - mit Namen nur, wenn nach `mail_name` einer bleibt; sonst `fallback`
    (schon uebersetzt) oder „Hallo,“. In der aktiven Sprache.
    """
    name = mail_name(first_name)
    if name:
        return tr("Hallo {name},", name=name)
    return fallback if fallback is not None else tr("Hallo,")


def enabled() -> bool:
    return bool(getattr(settings, "MAIL_CONFIGURED", False))


def product_name() -> str:
    product = getattr(settings, "PRODUCT", None)
    return getattr(product, "label", "") or "modulstack.app"


def eligible(user) -> bool:
    """
    Ein aktives Konto mit Adresse und Passwort - oder ein Portal-Zugang ohne Passwort (Anmeldelink,
    Code): der setzt so sein erstes, wenn das Portal eines verlangt (Kunden-Portal 0.5). Ein Konto des
    Teams aus dem Anmeldedienst bekommt nie eines (Sicherheits-Review 25.10.2026).
    """
    if not (user.is_active and user.email):
        return False
    if user.has_usable_password():
        return True
    from core.backend.platform.portal import is_portal

    return is_portal(user)


def link_for(user) -> str:
    """Der Link zum neuen Passwort - fuer ein Portal-Konto unter der Portal-Adresse seines Unternehmens."""
    from core.backend.platform.portal_brand import company_of, portal_base

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return f"{portal_base(company_of(user))}/passwort?uid={uid}&token={token}"


def sender_of(user) -> tuple[str, str | None]:
    """
    Name und Absender einer Mail an dieses Konto (Core 1.3.5, Stufe 4): an ein Portal-Konto im Namen
    seines Unternehmens (bei mehreren) und von dessen Absender; sonst Produkt und Server (`None`).
    """
    from core.backend.platform.portal_brand import company_of, mail_label, mail_sender

    company = company_of(user)
    if company is None:
        return product_name(), None
    return mail_label(company), mail_sender(company)


def password_mail(user, *, invitation: bool = False) -> EmailMessage | None:
    """Die Mail mit dem Link, fertig zum Senden - `None` ohne SMTP oder Adresse."""
    if not enabled() or not user.email:
        return None
    (name, sender), username = sender_of(user), user.get_username()
    days = max(1, settings.PASSWORD_RESET_TIMEOUT // 86400)
    # In der Sprache des Empfaengers - nicht in der dessen, der die Mail ausloest.
    with override(recipient_language(user)):
        hello = greeting(user.first_name)
        if invitation:
            subject = tr("Ihr Zugang zu {name}", name=name)
            text = [hello, "", tr("für Sie wurde ein Zugang zu {name} angelegt. Ihr Benutzername: {username}",
                                     name=name, username=username),
                    "", tr("Mit diesem Link legen Sie Ihr Passwort fest:"), link_for(user)]
        else:
            subject = tr("Neues Passwort für {name}", name=name)
            text = [hello, "", tr("mit diesem Link setzen Sie ein neues Passwort für {name} (Benutzername: {username}):",
                                     name=name, username=username), link_for(user),
                    "", tr("Haben Sie das nicht angefordert, ignorieren Sie diese Mail einfach.")]
        text += ["", tr("Der Link gilt {days} Tage und nur einmal.", days=days)]
    return EmailMessage(subject, "\n".join(text), from_email=sender, to=[user.email])


def _send(message: EmailMessage) -> bool:
    try:
        message.send()
    except Exception as error:  # eine kaputte Mail ist kein Absturz der Anmeldeseite
        logger.warning("Passwort-Mail nicht verschickt: %s", error)
        return False
    return True


def send_password_link(user, *, invitation: bool = False) -> bool:
    """Die Mail mit dem Link. `False`, wenn sie nicht hinausging (kein SMTP, keine Adresse, Fehler)."""
    message = password_mail(user, invitation=invitation)
    return message is not None and _send(message)


def send_login_link(user, url: str) -> bool:
    """
    Die Mail mit dem Anmeldelink eines Portal-Kontos (`platform/portal.py`). `False`, wenn sie nicht
    hinausging. In der Sprache des Empfängers.
    """
    if not enabled() or not user.email:
        return False
    name, sender = sender_of(user)
    with override(recipient_language(user)):
        subject = tr("Ihr Zugang zu {name}", name=name)
        text = [greeting(user.first_name), "", tr("für Sie wurde ein Zugang zu {name} angelegt. Mit diesem Link melden Sie sich an:",
                                 name=name),
                url, "", tr("Bewahren Sie den Link wie ein Passwort auf. Nach dem ersten Anmelden legen Sie ein "
                            "eigenes Passwort fest - danach gilt der Link nicht mehr.")]
    try:
        EmailMessage(subject, "\n".join(text), from_email=sender, to=[user.email]).send()
    except Exception as error:  # eine kaputte Mail ist kein Absturz
        logger.warning("Mail mit Anmeldelink nicht verschickt: %s", error)
        return False
    return True


def in_background(job) -> None:
    """
    `job` nach der Antwort laufen lassen - in einem eigenen Faden mit eigener Datenbankverbindung, die
    danach geschlossen wird. So dauert die Antwort gleich lang, ob es das Konto gibt oder nicht: der
    Mailserver ist der langsame Teil.
    """
    def run():
        try:
            job()
        finally:
            # Braucht der Auftrag die Datenbank (der Code der Portal-Anmeldung), gehört die Verbindung
            # diesem Faden - sie geht mit ihm zu.
            from django.db import connections

            connections.close_all()

    threading.Thread(target=run, name="password-reset-mail", daemon=True).start()


def request_reset(login: str) -> None:
    """Zu Benutzername oder E-Mail je Konto einen Link - still, wenn es keines gibt; gesendet nach der Antwort."""
    login = (login or "").strip()
    if not login or not enabled():
        return
    users = get_user_model().objects.filter(Q(username__iexact=login) | Q(email__iexact=login))
    messages = []
    for user in users[:5]:
        if not eligible(user):
            continue
        key = f"password-reset:{user.pk}"
        if cache.get(key):
            continue
        cache.set(key, True, COOLDOWN)
        message = password_mail(user)
        if message is not None:
            messages.append(message)
    if messages:
        in_background(lambda: [_send(message) for message in messages])


class ResetError(ValueError):
    """Link ungültig oder Passwort zu schwach - die Meldung sagt was."""


def confirm_reset(uid: str, token: str, new_password: str):
    try:
        pk = force_str(urlsafe_base64_decode(uid or ""))
        user = get_user_model().objects.filter(pk=pk).first()
    except (ValueError, TypeError, OverflowError):
        user = None
    if user is None or not user.is_active or not default_token_generator.check_token(user, token or ""):
        raise ResetError(tr("Der Link ist abgelaufen oder schon benutzt. Fordern Sie einen neuen an."))
    try:
        validate_password(new_password or "", user)
    except ValidationError as error:
        raise ResetError(" ".join(error.messages)) from error
    user.set_password(new_password)
    user.save(update_fields=["password"])
    # Wer sein Passwort zuruecksetzt, hat es vielleicht verloren: Schluessel und Anmeldungen von
    # Diensten (claude.ai) gelten nicht weiter (Sicherheits-Review 21.10.2026).
    from django.utils import timezone

    from core.backend.platform.models import ApiKey

    ApiKey.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    return user
