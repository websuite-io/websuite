"""
Anmelden im Portal in zwei Schritten (Kunden-Portal 0.5, gewünscht am 27.10.2026).

Erst die E-Mail-Adresse, dann je nach Zugang:

- **Passwort** - der Zugang hat ein nutzbares Passwort (Portal-Konto oder Konto des Teams).
- **Code** - kein Passwort hinterlegt: sechs Ziffern per Mail, `CODE_MINUTES` gültig, einmal
  einzulösen, nach `MAX_ATTEMPTS` falschen Eingaben ungültig. Nur, wenn das Unternehmen es erlaubt
  (`Company.portal_code_login`, CRM → Einstellungen → Kunden-Portal) und Mails hinausgehen.
- **Passwort setzen** - Code nicht erlaubt: die Seite verweist auf „Passwort vergessen“.

Keine Aufzählung von Konten: eine unbekannte Adresse, ein gesperrter Zugang, ein Zugang eines anderen
Unternehmens (`portal_brand.host_allows`) und ein Konto des Teams ohne Passwort (Anmeldedienst) ergeben
dieselbe Antwort wie ein Zugang ohne Passwort - nur geht keine Mail hinaus. Gesendet wird nach der
Antwort (`password_reset.in_background`), damit sie gleich lange dauert. Dass es zu einer Adresse
ein Konto **mit** Passwort gibt, verrät der Passwortschritt - bewusst hingenommen, gebremst
(`START_LIMIT` je Adresse des Browsers).

Ob der Code erlaubt ist, hängt nie am Konto, sondern an der Adresse, unter der die Seite läuft: die
Portal-Adresse eines Unternehmens nimmt dessen Einstellung; jede andere Adresse erlaubt den Code nur,
wenn **alle** Unternehmen ihn erlauben - sonst unterschiede sich die Antwort für Zugänge verschiedener
Unternehmen, und man erführe, wem eine Adresse gehört.

Gespeichert wird der Code als weitere Art des Anmeldelinks (`ApiKey`, Art `code`) - als HMAC mit
`SECRET_KEY` über Kennung der Zeile und Code, nie im Klartext und nie im Protokoll. Ein neuer Code
widerruft den alten. Als Bearer gilt er nie (keine Erweiterung meldet die Art an, und der Hash ist
kein SHA-256 eines Geheimnisses).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.backend.i18n import override, recipient_language, tr

#: So lange gilt ein Code.
CODE_MINUTES = 30
#: So viele falsche Eingaben verträgt ein Code - dann gilt er nicht mehr.
MAX_ATTEMPTS = 5
#: Frühestens nach so vielen Sekunden geht ein neuer Code an dieselbe Adresse.
RESEND_SECONDS = 60
#: Codes je E-Mail-Adresse und je Adresse des Browsers in einer Stunde.
SEND_LIMIT, SEND_IP_LIMIT, SEND_WINDOW = 5, 10, timedelta(hours=1)
#: Erste Schritte je Adresse des Browsers - bremst das Abfragen, wer ein Passwort hat.
START_LIMIT, START_WINDOW = 30, timedelta(minutes=15)
#: Falsche Codes je Konto in 24 Stunden - danach keine Code-Anmeldung mehr für das Konto, bis es
#: sich mit Passwort oder Anmeldelink anmeldet (`code_locked`, `throttle.on_logged_in`).
ACCOUNT_FAIL_LIMIT, ACCOUNT_FAIL_WINDOW = 10, timedelta(hours=24)

PASSWORD, CODE, SET_PASSWORD = "password", "code", "set_password"


def normalize(address) -> str:
    return str(address or "").strip()[:254]


def throttle_name(address: str) -> str:
    """Unter diesem Namen zählt die Bremse falsche Codes einer Adresse (`throttle.failed`)."""
    return f"#code:{address.lower()}"


def find_account(request, address: str):
    """
    Das aktive Konto zu einer Adresse, das sich unter dieser Adresse der Seite anmelden darf - oder
    `None`. Zuerst der Benutzername (bei Portal-Zugängen die E-Mail-Adresse), dann die E-Mail-Adresse,
    wenn sie genau ein passendes Konto hat.
    """
    from core.backend.platform.portal_brand import host_allows

    if not address or len(address) > 254:
        return None
    users = get_user_model().objects.filter(is_active=True)
    by_name = [user for user in users.filter(username__iexact=address)[:2] if host_allows(request, user)]
    if len(by_name) == 1:
        return by_name[0]
    by_mail = [user for user in users.filter(email__iexact=address)[:5] if host_allows(request, user)]
    return by_mail[0] if len(by_mail) == 1 else None


def code_allowed(request) -> bool:
    """Gibt es hier die Anmeldung per Code? Nur mit Mail, und nach der Einstellung (siehe oben)."""
    from core.backend.accounts.password_reset import enabled
    from core.backend.platform.models import Company
    from core.backend.platform.portal_brand import company_for_host

    if not enabled():
        return False
    company = company_for_host(request)
    if company is not None:
        return bool(company.portal_code_login)
    return not Company.objects.filter(portal_code_login=False).exists()


def step_for(request, user) -> str:
    """Der zweite Schritt für dieses Konto (`None`: unbekannt) - ohne Passwort für alle gleich."""
    if user is not None and user.has_usable_password():
        return PASSWORD
    return CODE if code_allowed(request) else SET_PASSWORD


def code_hash(key_id, code: str) -> str:
    """HMAC mit `SECRET_KEY` über Kennung und Code - die Kennung macht jeden Hash eindeutig."""
    message = f"{key_id}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def issue_code(user) -> str:
    """Einen neuen Code für ein Portal-Konto - nur jetzt im Klartext. Der alte gilt nicht mehr."""
    from core.backend.platform.models import ApiKey

    now = timezone.now()
    with transaction.atomic():
        ApiKey.objects.filter(user=user, kind=ApiKey.CODE, revoked_at__isnull=True).update(revoked_at=now)
        # Alte Codes räumen sich selbst weg - sie taugen zu nichts mehr.
        ApiKey.objects.filter(user=user, kind=ApiKey.CODE, created_at__lt=now - timedelta(days=1)).delete()
        code = f"{secrets.randbelow(10**6):06d}"
        key_id = uuid.uuid4()
        ApiKey.objects.create(id=key_id, user=user, name="Anmeldecode", kind=ApiKey.CODE, scope=ApiKey.READ,
                              prefix="", key_hash=code_hash(key_id, code),
                              expires_at=now + timedelta(minutes=CODE_MINUTES))
    return code


def check_code(user, code: str) -> bool:
    """
    Stimmt der Code? Einmal einzulösen: die Zeile wird gesperrt (`select_for_update`) und gilt danach
    nicht mehr. Jeder falsche Versuch zählt; beim `MAX_ATTEMPTS`-ten ist der Code verbraucht.
    """
    from core.backend.platform.models import ApiKey

    now = timezone.now()
    with transaction.atomic():
        key = (ApiKey.objects.select_for_update()
               .filter(user=user, kind=ApiKey.CODE, revoked_at__isnull=True, expires_at__gt=now)
               .order_by("-created_at").first())
        if key is None:
            return False
        if len(code) == 6 and code.isdigit() and hmac.compare_digest(key.key_hash, code_hash(key.pk, code)):
            key.revoked_at = key.last_used_at = now
            key.save(update_fields=["revoked_at", "last_used_at"])
            return True
        key.attempts += 1
        if key.attempts >= MAX_ATTEMPTS:
            key.revoked_at = now
        key.save(update_fields=["attempts", "revoked_at"])
        return False


def _lock_key(user) -> str:
    return f"code-lock:{user.pk}"


def code_locked(user) -> bool:
    """Ist die Code-Anmeldung für dieses Konto aus (zu viele falsche Codes)?"""
    from core.backend.platform.models import LoginThrottle

    return LoginThrottle.objects.filter(key=_lock_key(user), blocked_until__gt=timezone.now()).exists()


def count_failure(user) -> None:
    """
    Einen falschen Code für dieses Konto zählen - über alle Adressen. Beim `ACCOUNT_FAIL_LIMIT`-ten in
    24 Stunden ist die Code-Anmeldung aus und offene Codes gelten nicht mehr.
    """
    from core.backend.accounts import throttle
    from core.backend.platform.models import ApiKey, LoginThrottle

    if not throttle.too_often(f"code-fail:{user.pk}", ACCOUNT_FAIL_LIMIT - 1, ACCOUNT_FAIL_WINDOW):
        return
    now = timezone.now()
    LoginThrottle.objects.update_or_create(key=_lock_key(user), defaults={
        "window_start": now, "blocked_until": now + timedelta(days=3650)})
    ApiKey.objects.filter(user=user, kind=ApiKey.CODE, revoked_at__isnull=True).update(revoked_at=now)


def unlock(user) -> None:
    """Nach einer Anmeldung (Passwort, Anmeldelink): die Code-Anmeldung geht wieder."""
    from core.backend.platform.models import LoginThrottle

    LoginThrottle.objects.filter(key__in=(_lock_key(user), f"rate:code-fail:{user.pk}")).delete()


def code_mail(user, code: str) -> EmailMessage | None:
    """Die Mail mit dem Code - im Namen und vom Absender des Unternehmens, in der Sprache des Empfängers."""
    from core.backend.accounts.password_reset import greeting, sender_of

    if not user.email:
        return None
    name, sender = sender_of(user)
    with override(recipient_language(user)):
        subject = tr("Ihr Anmeldecode für {name}", name=name)
        text = [greeting(user.first_name), "",
                tr("Ihr Code für die Anmeldung bei {name}:", name=name), "", code, "",
                tr("Der Code gilt {minutes} Minuten und nur einmal.", minutes=CODE_MINUTES), "",
                tr("Haben Sie das nicht angefordert, ignorieren Sie diese Mail einfach.")]
    return EmailMessage(subject, "\n".join(text), from_email=sender, to=[user.email])


def send_code(user) -> None:
    """
    Einen Code an ein Portal-Konto ohne Passwort - höchstens einer je `RESEND_SECONDS`. Für jede
    Adresse derselbe Weg: die Arbeit (Code anlegen, Mail bauen und senden) läuft immer erst nach der
    Antwort (`in_background`), auch wenn es nichts zu tun gibt - so dauert die Antwort gleich lang.
    """
    from core.backend.accounts.password_reset import in_background

    pk = getattr(user, "pk", None)
    in_background(lambda: _send_code(pk))


def _send_code(pk) -> None:
    from core.backend.accounts.password_reset import _send
    from core.backend.platform.portal import is_portal

    user = get_user_model().objects.filter(pk=pk, is_active=True).first() if pk is not None else None
    if user is None or user.has_usable_password() or not user.email or not is_portal(user) or code_locked(user):
        return
    key = f"portal-code:{user.pk}"
    if cache.get(key):
        return
    cache.set(key, True, RESEND_SECONDS)
    message = code_mail(user, issue_code(user))
    if message is not None:
        _send(message)
