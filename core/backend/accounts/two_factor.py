"""
Der zweite Faktor (Core 1.3.8, für das Kunden-Portal 1.0): TOTP nach RFC 6238 mit
Wiederherstellungscodes, für Konten, die sich **lokal** anmelden - Portal-Zugänge und Konten des
Teams mit eigenem Passwort. Konten aus Libre Workspace (OIDC) haben ihn dort.

**TOTP.** HMAC-SHA1, 30 Sekunden, 6 Ziffern - was jede Authenticator-App kann (RFC 6238 auf
RFC 4226). Gebaut mit `hmac`/`hashlib` der Standardbibliothek, weil das Verfahren aus wenigen Zeilen
besteht und das Projekt dafür kein Paket hat; geprüft gegen die Testwerte aus RFC 6238
(`test_two_factor.py`). Angenommen wird der Schritt davor, jetzt und danach (Uhren gehen nach); ein
angenommener Schritt gilt nie wieder (`TwoFactor.last_step`).

**Geheimnis** 160 Bit aus `secrets`, verschlüsselt gespeichert (`platform/sealed.py`).
**Wiederherstellungscodes:** zehn, je 16 Zeichen (≈ 80 Bit), nur als SHA-256 gespeichert, jeder
einmal; nur bei der Bestätigung und beim Erneuern im Klartext.

**Wann er greift** (entschieden am 28.10.2026): nach **jedem** ersten Faktor - Passwort, Code per
Mail, Anmeldelink. Der Code per Mail und der Anmeldelink beweisen nur das Postfach; wer es übernimmt,
setzte sonst mit „Passwort vergessen“ oder dem Code den zweiten Faktor außer Kraft. Die Anmeldung
endet dann nicht mit `login()`, sondern mit einer **offenen Anmeldung** in der Sitzung
(`PENDING`, 5 Minuten, 5 Versuche), die `POST /api/auth/2fa/verify` mit dem Code abschließt.

**Für jeden Weg gleich:** `TwoFactorMiddleware` meldet jede Sitzung eines Kontos mit zweitem
Faktor ab, die ihn nicht bestanden hat (`VERIFIED` fehlt) - auch nach einer Anmeldung über `/admin`
oder die Freigabe für claude.ai, und jede ältere Sitzung, wenn der zweite Faktor neu eingerichtet wird.

**Pflicht** je Unternehmen für dessen Portal-Zugänge (`Company.portal_two_factor`): wer ihn noch nicht
hat, erreicht nach der Anmeldung nur die Einrichtung (`SETUP_PATHS`), sonst 403 mit
`code: two_factor_setup`. Für Konten des Teams ist er freiwillig. Auf einer Demo-Instanz richten
Demo-Konten keinen ein (`demo_gate`, frische Anmeldung), und die Pflicht gilt für sie nicht.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from django.db import transaction
from django.utils import timezone

PURPOSE = "core.two_factor"
STEP, DIGITS, DRIFT = 30, 6, 1
#: So lange gilt eine Einrichtung ohne Bestätigung, eine offene Anmeldung und ihre Versuche.
SETUP_SECONDS, PENDING_SECONDS, PENDING_ATTEMPTS = 15 * 60, 5 * 60, 5
RECOVERY_COUNT, RECOVERY_LENGTH = 10, 16
#: Ohne 0/O, 1/l/i - man tippt sie von Papier ab.
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
#: Falsche Codes je Konto in einer Stunde, über alle Adressen - danach eine Stunde nichts.
ACCOUNT_FAIL_LIMIT = 10

PENDING = "modulstack_2fa_pending"
VERIFIED = "modulstack_2fa_ok"

#: Was ein Portal-Zugang erreicht, solange ihm der zweite Faktor fehlt, den sein Unternehmen verlangt.
SETUP_PATHS = ("/api/auth/me", "/api/auth/logout", "/api/auth/config", "/api/auth/reauth", "/api/auth/password")
SETUP_PREFIXES = ("/api/auth/2fa",)
SETUP_READ = ("/api/brand", "/api/modules/enabled", "/api/i18n/overrides", "/api/auth/avatar")


# --- TOTP (RFC 6238) -------------------------------------------------------------------------


def new_secret() -> str:
    """160 Bit, Base32 ohne `=` - so, wie Authenticator-Apps es nehmen."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    text = secret.strip().replace(" ", "").upper()
    return base64.b32decode(text + "=" * (-len(text) % 8))


def hotp(key: bytes, counter: int, digits: int = DIGITS, digest=hashlib.sha1) -> str:
    """RFC 4226: HMAC über den Zähler, dynamisch gekürzt."""
    mac = hmac.new(key, struct.pack(">Q", counter), digest).digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10 ** digits).zfill(digits)


def totp(secret: str, at: float | None = None) -> str:
    return hotp(_key(secret), int((time.time() if at is None else at) // STEP))


def matching_step(secret: str, code: str, *, after: int = 0, at: float | None = None) -> int | None:
    """Der Zeitschritt, zu dem `code` passt (±`DRIFT`), und nur einer nach `after` - sonst `None`."""
    code = "".join(str(code or "").split())
    if len(code) != DIGITS or not code.isdigit():
        return None
    key = _key(secret)
    now = int((time.time() if at is None else at) // STEP)
    for step in range(now - DRIFT, now + DRIFT + 1):
        if step > after and hmac.compare_digest(hotp(key, step), code):
            return step
    return None


def otpauth_uri(secret: str, account: str, issuer: str) -> str:
    """Was der QR-Code enthält - `otpauth://totp/<Aussteller>:<Konto>?secret=…` (Key URI Format)."""
    label = quote(f"{issuer}:{account}", safe=":@")
    return (f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer, safe='')}"
            f"&algorithm=SHA1&digits={DIGITS}&period={STEP}")


# --- Wiederherstellungscodes --------------------------------------------------------------------


def _normalize(code: str) -> str:
    return "".join(ch for ch in str(code or "").lower() if ch.isalnum())


def recovery_hash(code: str) -> str:
    return hashlib.sha256(_normalize(code).encode()).hexdigest()


def new_recovery_codes() -> list[str]:
    codes = []
    for _ in range(RECOVERY_COUNT):
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(RECOVERY_LENGTH))
        codes.append("-".join(raw[i:i + 4] for i in range(0, RECOVERY_LENGTH, 4)))
    return codes


# --- Zustand am Konto ---------------------------------------------------------------------------


def _row(user):
    from core.backend.platform.models import TwoFactor

    if user is None or not getattr(user, "pk", None):
        return None
    return TwoFactor.objects.filter(user_id=user.pk).first()


def enabled(user) -> bool:
    from core.backend.platform.models import TwoFactor

    if user is None or not getattr(user, "pk", None):
        return False
    return TwoFactor.objects.filter(user_id=user.pk, confirmed_at__isnull=False).exists()


def available(user) -> bool:
    """Kann dieses Konto einen einrichten? Nicht ein Konto aus dem Anmeldedienst (dort liegt er)."""
    from core.backend.accounts.reauth import method

    return method(user) != "oidc"


def required(user) -> bool:
    """Verlangt das Unternehmen dieses Portal-Zugangs den zweiten Faktor? (Nie für Demo-Konten einer Demo.)"""
    from core.backend.platform.demo import demo_locked
    from core.backend.platform.portal import portal_account

    account = portal_account(user)
    if account is None or demo_locked(user):
        return False
    return bool(getattr(account.company, "portal_two_factor", False))


def setup_required(user) -> bool:
    return required(user) and not enabled(user)


def status(user) -> dict:
    row = _row(user)
    confirmed = row is not None and row.confirmed_at is not None
    return {"enabled": confirmed, "required": required(user), "available": available(user),
            "setup_required": required(user) and not confirmed,
            "recovery_left": len(row.recovery or []) if confirmed else 0,
            "confirmed_at": row.confirmed_at.isoformat() if confirmed else None}


def begin_setup(user, issuer: str) -> dict:
    """Ein neues Geheimnis (noch nicht gültig) - ersetzt eine angefangene Einrichtung. Nur jetzt im Klartext."""
    from core.backend.platform.models import TwoFactor
    from core.backend.platform.sealed import seal

    secret = new_secret()
    TwoFactor.objects.update_or_create(user=user, defaults={
        "secret": seal(secret, PURPOSE), "confirmed_at": None, "last_step": 0, "recovery": []})
    account = user.email or user.get_username()
    return {"secret": secret, "uri": otpauth_uri(secret, account, issuer), "issuer": issuer, "account": account}


def _secret(row) -> str | None:
    from core.backend.platform.sealed import SealError, unseal

    try:
        return unseal(row.secret, PURPOSE)
    except SealError:
        return None


def confirm_setup(user, code: str) -> list[str] | None:
    """Die Einrichtung mit einem Code bestätigen - dann gilt er, und es gibt die Wiederherstellungscodes (einmal)."""
    from core.backend.platform.models import TwoFactor

    with transaction.atomic():
        row = TwoFactor.objects.select_for_update().filter(user_id=user.pk, confirmed_at__isnull=True).first()
        if row is None or (timezone.now() - row.updated_at).total_seconds() > SETUP_SECONDS:
            return None
        secret = _secret(row)
        step = matching_step(secret, code) if secret else None
        if step is None:
            return None
        codes = new_recovery_codes()
        row.confirmed_at, row.last_step = timezone.now(), step
        row.recovery = [recovery_hash(c) for c in codes]
        row.save(update_fields=["confirmed_at", "last_step", "recovery", "updated_at"])
    return codes


def check(user, code: str) -> str | None:
    """
    Stimmt der Code - aus der App (`totp`) oder ein Wiederherstellungscode (`recovery`, danach
    verbraucht)? `None`, wenn nicht. Kein Code gilt zweimal, auch nicht in zwei Anfragen zugleich:
    verbraucht wird mit einem bedingten Update (`last_step` kleiner, `updated_at` unveraendert) -
    das trifft nur eine Anfrage, auch unter SQLite, wo `select_for_update` nichts sperrt.
    """
    from core.backend.platform.models import TwoFactor

    with transaction.atomic():
        row = TwoFactor.objects.select_for_update().filter(user_id=user.pk, confirmed_at__isnull=False).first()
        if row is None:
            return None
        text = "".join(str(code or "").split())
        if len(text) == DIGITS and text.isdigit():
            secret = _secret(row)
            step = matching_step(secret, text, after=row.last_step) if secret else None
            if step is None:
                return None
            used = TwoFactor.objects.filter(pk=row.pk, last_step__lt=step).update(
                last_step=step, updated_at=timezone.now())
            return "totp" if used == 1 else None
        wanted = recovery_hash(text)
        if len(_normalize(text)) != RECOVERY_LENGTH:
            return None
        for stored in list(row.recovery or []):
            if hmac.compare_digest(stored, wanted):
                left = [h for h in row.recovery if h != stored]
                used = TwoFactor.objects.filter(pk=row.pk, updated_at=row.updated_at).update(
                    recovery=left, updated_at=timezone.now())
                return "recovery" if used == 1 else None
    return None


def renew_recovery(user) -> list[str]:
    from core.backend.platform.models import TwoFactor

    codes = new_recovery_codes()
    TwoFactor.objects.filter(user_id=user.pk, confirmed_at__isnull=False).update(
        recovery=[recovery_hash(c) for c in codes], updated_at=timezone.now())
    return codes


def remove(user) -> bool:
    """Den zweiten Faktor entfernen (selbst oder durch das Team) - `True`, wenn es einen gab."""
    from core.backend.platform.models import TwoFactor

    return TwoFactor.objects.filter(user_id=user.pk).delete()[0] > 0


def program_access(user):
    """Eigene Schluessel und OAuth-Tokens (MCP), die noch gelten - sie fragen nie nach dem zweiten Faktor."""
    from core.backend.platform.models import ApiKey

    return ApiKey.objects.filter(user_id=user.pk, kind__in=(ApiKey.KEY, ApiKey.OAUTH), revoked_at__isnull=True)


def revoke_program_access(user) -> int:
    """Alle eigenen Schluessel und OAuth-Tokens widerrufen - wie viele es waren."""
    return program_access(user).update(revoked_at=timezone.now())


# --- Bremse ------------------------------------------------------------------------------------


def throttle_name(user) -> str:
    return f"#2fa:{user.pk}"


def account_blocked(user) -> bool:
    from core.backend.platform.models import LoginThrottle

    return LoginThrottle.objects.filter(key=f"2fa-lock:{user.pk}", blocked_until__gt=timezone.now()).exists()


def count_failure(request, user) -> None:
    """Ein falscher Code - je Konto und Adresse (`throttle.failed`) und je Konto über alle Adressen."""
    from datetime import timedelta

    from core.backend.accounts import throttle
    from core.backend.platform.models import LoginThrottle

    throttle.failed(request, throttle_name(user))
    if throttle.too_often(f"2fa-fail:{user.pk}", ACCOUNT_FAIL_LIMIT - 1, timedelta(hours=1)):
        now = timezone.now()
        LoginThrottle.objects.update_or_create(key=f"2fa-lock:{user.pk}", defaults={
            "window_start": now, "blocked_until": now + timedelta(hours=1)})


def blocked(request, user) -> bool:
    from core.backend.accounts import throttle

    return throttle.blocked(request, throttle_name(user)) or account_blocked(user)


# --- Anmelden in zwei Schritten -----------------------------------------------------------------


def hold(request, user, backend: str) -> None:
    """Der erste Faktor stimmt: in der Sitzung merken, wer sich gerade anmeldet - angemeldet ist noch niemand."""
    request.session[PENDING] = {"uid": user.pk, "at": time.time(), "backend": backend, "attempts": 0}


def pending_user(request):
    """Das Konto der offenen Anmeldung - `None`, wenn keine offen oder sie abgelaufen ist."""
    from django.contrib.auth import get_user_model

    pending = request.session.get(PENDING)
    if not isinstance(pending, dict) or time.time() - float(pending.get("at") or 0) > PENDING_SECONDS:
        request.session.pop(PENDING, None)
        return None, None
    user = get_user_model().objects.filter(pk=pending.get("uid"), is_active=True).first()
    if user is None:
        request.session.pop(PENDING, None)
        return None, None
    return user, pending


def count_pending_attempt(request, pending: dict) -> None:
    pending["attempts"] = int(pending.get("attempts") or 0) + 1
    if pending["attempts"] >= PENDING_ATTEMPTS:
        request.session.pop(PENDING, None)
    else:
        request.session[PENDING] = pending


def mark_verified(request, user) -> None:
    request.session[VERIFIED] = user.pk


# --- Die Tür -------------------------------------------------------------------------------------


def _under(path: str, base: str) -> bool:
    return path == base or path.startswith(base + "/")


def allowed_during_setup(path: str, method: str) -> bool:
    if path in SETUP_PATHS or any(_under(path, p) for p in SETUP_PREFIXES):
        return True
    return method in ("GET", "HEAD", "OPTIONS") and any(_under(path, p) for p in SETUP_READ)


class TwoFactorMiddleware:
    """
    Nach der Anmeldung von Django, vor der Tür des Portals: eine Sitzung ohne bestandenen zweiten
    Faktor eines Kontos, das einen hat, ist keine - abmelden. Fehlt der Faktor, den das Unternehmen
    verlangt, nur die Einrichtung.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            if request.session.get(VERIFIED) != user.pk and enabled(user):
                from django.contrib.auth import logout

                logout(request)
            elif request.path.startswith("/api/") and setup_required(user) and not allowed_during_setup(request.path, request.method):
                from django.http import JsonResponse

                from core.backend.i18n import tr

                return JsonResponse({"detail": tr("Bitte zuerst den zweiten Faktor einrichten."),
                                     "code": "two_factor_setup"}, status=403)
        return self.get_response(request)
