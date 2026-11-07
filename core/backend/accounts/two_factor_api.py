"""
Der zweite Faktor über die API (Core 1.3.8) - `/api/auth/2fa`. Die Regeln stehen in `two_factor.py`.

- `POST /verify` - ohne Anmeldung: schließt die offene Anmeldung mit dem Code aus der App oder einem
  Wiederherstellungscode ab. CSRF (Login-CSRF), Bremse je Konto und Adresse und je Konto über alle
  Adressen, höchstens 5 Versuche je offener Anmeldung, 5 Minuten.
- `GET ""` - Stand des eigenen Kontos.
- `POST /setup`, `POST /confirm` - einrichten: frisch angemeldet (ein Geheimnis entsteht), bestätigen
  mit einem Code; danach einmal die Wiederherstellungscodes.
- `POST /recovery` - neue Wiederherstellungscodes: frisch angemeldet und mit einem gültigen Code.
- `DELETE ""` - abschalten: frisch angemeldet und mit einem gültigen Code; nicht, wenn das
  Unternehmen ihn verlangt.

Alles nur mit Sitzung (`/api/auth/` steht in `SESSION_ONLY`), für Portal-Konten freigegeben
(`portal_gate.AUTH_PREFIXES`); auf einer Demo für Demo-Konten zu (`demo_gate`, frische Anmeldung).
"""

from django.views.decorators.csrf import csrf_protect
from ninja import Body, Router
from ninja.decorators import decorate_view
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts import two_factor
from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from core.backend.platform.event_log import record

router = Router(auth=None)


def _code(body: dict) -> str:
    return str(body.get("code") or "")[:40]


@router.post("/verify")
@decorate_view(csrf_protect)
def verify(request, body: dict = Body(...)):
    """Der zweite Schritt der Anmeldung - erst danach ist das Konto angemeldet."""
    from django.contrib.auth import login

    from core.backend.accounts import throttle
    from core.backend.accounts.auth_api import me_view
    from core.backend.accounts.reauth import mark_fresh
    from core.backend.platform.portal_brand import host_allows

    user, pending = two_factor.pending_user(request)
    if user is None or not host_allows(request, user):
        request.session.pop(two_factor.PENDING, None)
        # 410: nichts offen (abgelaufen, zu viele Versuche) - die Seite geht zum ersten Schritt zurück.
        raise HttpError(410, tr("Die Anmeldung ist abgelaufen. Bitte noch einmal anmelden."))
    if two_factor.blocked(request, user):
        raise HttpError(429, throttle.message())
    kind = two_factor.check(user, _code(body))
    if kind is None:
        two_factor.count_failure(request, user)
        two_factor.count_pending_attempt(request, pending)
        raise HttpError(401, tr("Der Code stimmt nicht."))
    request.session.pop(two_factor.PENDING, None)
    throttle.succeeded(request, two_factor.throttle_name(user))
    login(request, user, backend=pending.get("backend") or "django.contrib.auth.backends.ModelBackend")
    two_factor.mark_verified(request, user)
    mark_fresh(request)
    if kind == "recovery":
        record("core.two_factor.recovery_used", source="core", subject_type="auth.user", subject_id=user.pk,
               actor=user, properties={"left": two_factor.status(user)["recovery_left"]})
    return me_view(request)


@router.get("", auth=django_auth)
def get_status(request):
    return two_factor.status(request.user)


def _issuer(user) -> str:
    from core.backend.accounts.password_reset import sender_of

    return sender_of(user)[0] or "WebSuite"


@router.post("/setup", auth=django_auth)
def setup(request):
    """Ein neues Geheimnis für die App - Text und `otpauth://`-Adresse für den QR-Code, nur jetzt."""
    require_recent_login(request)
    if not two_factor.available(request.user):
        raise HttpError(400, tr("Dieses Konto meldet sich über den Anmeldedienst an - der zweite Faktor liegt dort."))
    if two_factor.enabled(request.user):
        raise HttpError(400, tr("Der zweite Faktor ist schon eingerichtet."))
    return two_factor.begin_setup(request.user, _issuer(request.user))


@router.post("/confirm", auth=django_auth)
def confirm(request, body: dict = Body(...)):
    """Die Einrichtung mit dem ersten Code bestätigen - die Antwort enthält einmal die Wiederherstellungscodes."""
    from core.backend.accounts import throttle

    user = request.user
    if two_factor.blocked(request, user):
        raise HttpError(429, throttle.message())
    codes = two_factor.confirm_setup(user, _code(body))
    if codes is None:
        two_factor.count_failure(request, user)
        raise HttpError(400, tr("Der Code stimmt nicht. Bitte den aktuellen Code aus der App eingeben."))
    two_factor.mark_verified(request, user)
    record("core.two_factor.enabled", source="core", subject_type="auth.user", subject_id=user.pk, actor=user)
    # Schluessel und Tokens von vorher fragen nie nach dem Faktor - die Seite bietet an, sie zu widerrufen.
    return {"recovery_codes": codes, "program_access": two_factor.program_access(user).count(),
            **two_factor.status(user)}


@router.post("/revoke-access", auth=django_auth)
def revoke_access(request):
    """Alle eigenen Schluessel und OAuth-Tokens widerrufen (nach dem Einrichten) - frisch angemeldet."""
    require_recent_login(request)
    revoked = two_factor.revoke_program_access(request.user)
    record("core.two_factor.access_revoked", source="core", subject_type="auth.user", subject_id=request.user.pk,
           actor=request.user, properties={"revoked": revoked})
    return {"revoked": revoked}


def _require_code(request, body: dict) -> None:
    from core.backend.accounts import throttle

    if two_factor.blocked(request, request.user):
        raise HttpError(429, throttle.message())
    if two_factor.check(request.user, _code(body)) is None:
        two_factor.count_failure(request, request.user)
        raise HttpError(400, tr("Der Code stimmt nicht."))


@router.post("/recovery", auth=django_auth)
def recovery(request, body: dict = Body(...)):
    """Neue Wiederherstellungscodes - die alten gelten danach nicht mehr."""
    require_recent_login(request)
    if not two_factor.enabled(request.user):
        raise HttpError(400, tr("Der zweite Faktor ist nicht eingerichtet."))
    _require_code(request, body)
    record("core.two_factor.recovery_renewed", source="core", subject_type="auth.user",
           subject_id=request.user.pk, actor=request.user)
    return {"recovery_codes": two_factor.renew_recovery(request.user), **two_factor.status(request.user)}


@router.delete("", auth=django_auth)
def disable(request, body: dict = Body(...)):
    """Den zweiten Faktor abschalten - frisch angemeldet und mit einem Code, nie gegen die Pflicht."""
    require_recent_login(request)
    user = request.user
    if not two_factor.enabled(user):
        two_factor.remove(user)  # eine angefangene Einrichtung
        return two_factor.status(user)
    if two_factor.required(user):
        raise HttpError(400, tr("Ihr Zugang braucht den zweiten Faktor - abschalten geht nicht."))
    _require_code(request, body)
    two_factor.remove(user)
    request.session.pop(two_factor.VERIFIED, None)
    record("core.two_factor.disabled", source="core", subject_type="auth.user", subject_id=user.pk, actor=user)
    return two_factor.status(user)


def reset_by_team(user, *, actor, company=None) -> bool:
    """
    Das Team setzt den zweiten Faktor eines Kontos zurück (Gerät verloren, keine Codes mehr) - der
    Aufrufer prüft Recht und frische Anmeldung (`require_recent_login`). Alle Sitzungen des Kontos
    gelten danach nicht mehr, ebenso seine Schlüssel und OAuth-Tokens (wer das Gerät nicht mehr hat,
    weiß nicht, wer sonst noch Zugang hat); es meldet sich neu an und richtet ihn, wo verlangt, neu ein.
    """
    removed = two_factor.remove(user)
    if removed:
        two_factor.revoke_program_access(user)
        from django.contrib.sessions.models import Session

        for session in Session.objects.all().iterator():
            if session.get_decoded().get("_auth_user_id") == str(user.pk):
                session.delete()
        record("core.two_factor.reset", source="core", subject_type="auth.user", subject_id=user.pk, actor=actor,
               company=company)
    return removed
