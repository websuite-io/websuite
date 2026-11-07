"""Session, CSRF and login endpoints for the websuite frontend.

The login flow re-expresses idm.views.user_login as a JSON state machine, but
calls the same helpers so the two interfaces cannot drift apart: the IP ban list
lives in the same cache keys, and the 2FA handshake uses the same session keys
and the same `totp_challenge_{session_key}` entry with the same 300 second
window as idm.views.get_totp_challenge_site.

One upstream behaviour is deliberately NOT reproduced: idm/views.py:171 loads
the TOTP device with `TOTPDevice.objects.get(id=...)` without binding it to
`pending_user_id` and without requiring `confirmed=True`, which lets anyone at
the second-factor step authenticate as the pending user with their own device.
_login_totp() scopes the lookup.
"""

import datetime
import os

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.csrf import ensure_csrf_cookie
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

import idm.idm
import idm.permissions
import idm.views as idm_views
from idm.idm import ensure_superuser_exists
from lac.utils.cache import (
    append_to_list_in_cache,
    clear_cache_key,
    get_list_from_cache,
    get_value_from_cache,
    set_value_in_cache,
)

from .errors import INVALID_CREDENTIALS, INVALID_TOTP, RATE_LIMITED, error_response
from .serializers import LoginSerializer, TotpChallengeSerializer

TOTP_CHALLENGE_SECONDS = 300


# --------------------------------------------------------------------------- #
# session
# --------------------------------------------------------------------------- #

def _user_payload(user):
    try:
        info = idm.idm.get_user_information(user)
    except Exception:
        info = {}
    return {
        "username": info.get("username", user.username),
        "display_name": (info.get("displayName") or user.get_full_name() or user.username).strip(),
        "first_name": info.get("first_name", user.first_name),
        "last_name": info.get("last_name", user.last_name),
        "mail": info.get("mail", user.email),
        "is_superuser": user.is_superuser,
        "is_staff": user.is_staff,
    }


def _permissions_payload(user):
    return {
        "system_admin": idm.permissions.is_system_admin(user),
        "user_admin": idm.permissions.is_user_or_system_admin(user),
        "only_user_admin": idm.permissions.is_only_user_admin(user),
    }


def _login_options():
    options = {
        "ldap_enabled": bool(getattr(settings, "AUTH_LDAP_ENABLED", False)),
        "disable_password_forgot": False,
        "blocking_message": None,
    }

    # unix.py performs an os.chdir() at import time and touches the filesystem,
    # so never let it break the session endpoint.
    try:
        import unix.unix_scripts.unix as unix

        options["disable_password_forgot"] = (
            unix.get_value("DISABLE_PASSWORD_FORGOT", "False") == "True"
        )
    except Exception:
        pass

    if options["ldap_enabled"]:
        try:
            import idm.ldap

            options["blocking_message"] = idm.ldap.is_ldap_fine_and_working()
        except Exception:
            pass

    return options


@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf(request):
    """Prime the csrftoken cookie so the SPA can send X-CSRFToken on writes."""
    return Response({"csrfToken": get_token(request)})


def _classic_portal_url():
    """Where the old portal answers, from Caddy's "Libre Workspace Portal Entry".

    Replaces the development address that used to be hard-coded in the SPA.
    None when the Caddyfile has no such entry (e.g. on a development machine).
    """
    try:
        from caddy_configuration.utils import get_all_caddy_entries

        for entry in get_all_caddy_entries():
            if entry.get("name") == "Libre Workspace Portal Entry":
                domain = (entry.get("first_domain") or "").strip()
                if not domain or domain.startswith(":"):
                    return None
                return domain if domain.startswith("http") else f"https://{domain}"
    except Exception:  # noqa: BLE001 - the session must answer regardless
        pass
    return None


@api_view(["GET"])
@permission_classes([AllowAny])
def session(request):
    """Everything the SPA shell needs in a single round trip."""
    payload = {
        "authenticated": request.user.is_authenticated,
        "user": None,
        "permissions": {"system_admin": False, "user_admin": False, "only_user_admin": False},
        "configured": bool(getattr(settings, "LINUX_ARBEITSPLATZ_CONFIGURED", False)),
        "language": translation.get_language(),
        "login_options": _login_options(),
        "classic_portal_url": _classic_portal_url(),
    }

    if request.user.is_authenticated:
        payload["user"] = _user_payload(request.user)
        payload["permissions"] = _permissions_payload(request.user)

    return Response(payload)


# --------------------------------------------------------------------------- #
# login
# --------------------------------------------------------------------------- #

def _challenge_key(request):
    return f"totp_challenge_{request.session.session_key}"


def _client_ip(request):
    return request.META.get("REMOTE_ADDR")


def _is_banned(request):
    idm_views._manage_failed_logins_and_bans()
    banned = [entry[0] for entry in get_list_from_cache("banned_ips")]
    return _client_ip(request) in banned


def _record_failed_attempt(request):
    append_to_list_in_cache(
        "login_tries",
        (_client_ip(request), datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )


def _second_factors(user):
    from django_otp_webauthn.utils import get_credential_model

    WebAuthnCredential = get_credential_model()
    devices = list(user.totpdevice_set.filter(confirmed=True))
    has_webauthn = WebAuthnCredential.objects.filter(user=user, confirmed=True).exists()
    return devices, has_webauthn


def _start_2fa_challenge(request, user):
    """The side effects of idm.views.get_totp_challenge_site, without render()."""
    if request.session.session_key is None:
        request.session.create()
    set_value_in_cache(
        _challenge_key(request),
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        expiration_seconds=TOTP_CHALLENGE_SECONDS,
    )
    request.session["pending_user_id"] = user.id
    if hasattr(user, "backend"):
        request.session["pending_backend"] = user.backend


def _complete_login(request, user):
    user.backend = getattr(
        user, "backend", request.session.get("pending_backend", settings.AUTHENTICATION_BACKENDS[0])
    )
    login(request, user)
    for key in ("pending_user_id", "pending_backend", "force_2fa_setup"):
        request.session.pop(key, None)


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    if _is_banned(request):
        return error_response(
            RATE_LIMITED,
            _("Too many login attempts! Please try again later."),
            status=429,
        )

    if request.user.is_authenticated:
        return Response({"status": "ok"})

    serializer = LoginSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response("validation_failed", fields=serializer.errors)

    username = serializer.validated_data["username"].strip()
    password = serializer.validated_data["password"]

    # Users may log in with their mail address.
    if "@" in username and "." in username:
        try:
            import idm.ldap

            userdn = idm.ldap.get_user_dn_by_email(username)
            if userdn is None:
                _record_failed_attempt(request)
                return error_response(
                    INVALID_CREDENTIALS, _("Login failed! Please try with your username.")
                )
            username = idm.ldap.ldap_get_cn_of_dn(userdn)
        except Exception:
            pass

    # Without LDAP, upstream creates the local "Administrator" only when the old
    # dashboard is opened. Do the same here, but not before setup has finished,
    # or the account would get the example password from portal.conf.
    if getattr(settings, "LINUX_ARBEITSPLATZ_CONFIGURED", False):
        ensure_superuser_exists()

    user = authenticate(username=username, password=password)

    # Break-glass account, gated on an environment variable (see idm/views.py).
    superadmin_hash = os.environ.get("SUPERADMIN_PASSWORD_HASH", "")
    if superadmin_hash and username == "!superadmin":
        from django.contrib.auth import get_user_model
        from passlib.hash import argon2

        if argon2.verify(password, superadmin_hash):
            User = get_user_model()
            user = User.objects.filter(username="!superadmin").first()
            if user is None:
                user = User.objects.create_user(
                    username="!superadmin", is_superuser=True, is_staff=True
                )
                user.set_unusable_password()
                user.save()
            user.backend = settings.AUTHENTICATION_BACKENDS[0]
            _complete_login(request, user)
            return Response({"status": "ok"})

    if not (user and user.is_authenticated):
        _record_failed_attempt(request)
        return error_response(INVALID_CREDENTIALS, _("Login failed! Please try again."))

    # Upstream propagates the plaintext admin password to the Linux client user
    # here, because the regular password change path does not cover it.
    if username.lower() == "administrator":
        try:
            idm.idm.update_linux_client_password(username, password)
        except Exception:
            pass

    devices, has_webauthn = _second_factors(user)
    if devices or has_webauthn:
        _start_2fa_challenge(request, user)
        methods = (["totp"] if devices else []) + (["webauthn"] if has_webauthn else [])
        return Response(
            {
                "status": "2fa_required",
                "methods": methods,
                "totp_devices": [{"id": d.id, "name": d.name} for d in devices],
                "expires_in": TOTP_CHALLENGE_SECONDS,
            }
        )

    force_2fa = False
    try:
        import unix.unix_scripts.unix as unix

        force_2fa = unix.get_value("FORCE_2FA", "False") == "True"
    except Exception:
        pass

    if force_2fa:
        if request.session.session_key is None:
            request.session.create()
        request.session["pending_user_id"] = user.id
        request.session["pending_backend"] = getattr(
            user, "backend", settings.AUTHENTICATION_BACKENDS[0]
        )
        request.session["force_2fa_setup"] = True
        # The enrolment wizard is not rebuilt yet; hand off to the old portal.
        return Response(
            {"status": "2fa_setup_required", "setup_url": "/idm/force_2fa_setup"}
        )

    _complete_login(request, user)
    return Response({"status": "ok"})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_totp(request):
    if _is_banned(request):
        return error_response(RATE_LIMITED, status=429)

    pending_user_id = request.session.get("pending_user_id")
    if not pending_user_id:
        return error_response(
            "no_pending_login", _("No login is waiting for a second factor."), status=409
        )

    raw = get_value_from_cache(_challenge_key(request))
    if not raw:
        return error_response(
            "challenge_expired", _("The login attempt has expired. Please start again."), status=409
        )
    started = raw if isinstance(raw, datetime.datetime) else datetime.datetime.strptime(
        str(raw), "%Y-%m-%d %H:%M:%S"
    )
    if (datetime.datetime.now() - started).total_seconds() > TOTP_CHALLENGE_SECONDS:
        clear_cache_key(_challenge_key(request))
        return error_response(
            "challenge_expired", _("The login attempt has expired. Please start again."), status=409
        )

    serializer = TotpChallengeSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response("validation_failed", fields=serializer.errors)

    # Scoped to the pending user and to confirmed devices -- upstream is not.
    device = TOTPDevice.objects.filter(
        id=serializer.validated_data["device_id"],
        user_id=pending_user_id,
        confirmed=True,
    ).first()

    if device is None or not device.verify_token(serializer.validated_data["code"]):
        _record_failed_attempt(request)
        return error_response(
            INVALID_TOTP, _("Error: The TOTP code is not correct! Please try again.")
        )

    clear_cache_key(_challenge_key(request))
    _complete_login(request, device.user)
    return Response({"status": "ok"})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request)
    return Response(status=204)
