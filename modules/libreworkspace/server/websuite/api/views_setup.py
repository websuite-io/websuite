"""The first-time setup wizard's API. See setup.py for the why.

Everything here is AllowAny -- there is no user yet -- but only while the
server is unconfigured, and every step that matters needs the setup code first
(remembered in the session as ``websuite_setup_ok``). Progress stays readable
after the run, because the wizard keeps polling until the server reboots; its
log is only handed to the session that entered the code.
"""

from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import setup
from .errors import (
    ALREADY_CONFIGURED,
    ALREADY_STARTED,
    CODE_INVALID,
    CODE_REQUIRED,
    RATE_LIMITED,
    VALIDATION_FAILED,
    error_response,
)

SESSION_FLAG = "websuite_setup_ok"
CODE_ATTEMPTS = 5
CODE_LOCK_SECONDS = 300


def _verified(request) -> bool:
    return bool(request.session.get(SESSION_FLAG))


def _guard(request, need_code=True):
    """None when the request may proceed, otherwise the error response."""
    if setup.is_configured():
        return error_response(ALREADY_CONFIGURED, status=409)
    if need_code and not _verified(request):
        return error_response(CODE_REQUIRED, status=403)
    return None


def _setup_error(exc: setup.SetupError):
    status = 409 if exc.code == ALREADY_STARTED else 400
    if exc.code == "installer_missing":
        status = 500
    return error_response(exc.code, detail=exc.detail or None, fields=exc.fields or None, status=status)


@api_view(["GET"])
@permission_classes([AllowAny])
def state(request):
    if setup.is_configured():
        return Response({"configured": True})

    payload = {
        "configured": False,
        "started": setup.has_started(),
        "verified": _verified(request),
        "dry_run": setup.is_dry_run(),
        "system": setup.system_info(),
        "apps": setup.app_catalog(),
        "base": {"ram_mb": setup.BASE_RAM_MB, "disk_mb": setup.BASE_DISK_MB},
        "subdomains": setup.SUBDOMAINS,
        "code": None,
    }
    if not payload["started"]:
        code = setup.get_code()
        # Only the kiosk browser on the server's own screen is shown the code.
        if setup.is_local_request(request):
            payload["code"] = code
    return Response(payload)


@api_view(["POST"])
@permission_classes([AllowAny])
def verify_code(request):
    blocked = _guard(request, need_code=False)
    if blocked:
        return blocked

    key = f"websuite_setup_code_failures_{setup.client_ip(request)}"
    failures = cache.get(key, 0)
    if failures >= CODE_ATTEMPTS:
        return error_response(RATE_LIMITED, status=429)

    if not setup.check_code(request.data.get("code", "")):
        cache.set(key, failures + 1, CODE_LOCK_SECONDS)
        return error_response(CODE_INVALID, fields={"code": CODE_INVALID})

    cache.delete(key)
    request.session[SESSION_FLAG] = True
    return Response({"verified": True})


@api_view(["POST"])
@permission_classes([AllowAny])
def check(request):
    """Validate the wizard's data without starting anything."""
    blocked = _guard(request)
    if blocked:
        return blocked

    fields = {}
    password_message = ""
    if "password" in request.data:
        password_message = setup.password_error(request.data.get("password", ""))
        if password_message:
            fields["password"] = "password_invalid"
    try:
        setup.parse_config(request.data)
    except setup.SetupError as exc:
        fields.update(exc.fields)
    return Response({"ok": not fields, "fields": fields, "password_message": password_message})


@api_view(["POST"])
@permission_classes([AllowAny])
def dns_check(request):
    blocked = _guard(request)
    if blocked:
        return blocked

    domain = setup.normalize_domain(request.data.get("domain", ""))
    error = setup.domain_error(domain)
    if error:
        return error_response(VALIDATION_FAILED, fields={"domain": error})

    # "@" and "*" are always needed: even without apps the WebSuite answers at
    # websuite.<domain> and the old portal at portal.<domain>.
    mail = "mail" in (request.data.get("apps") or [])
    return Response(setup.dns_status(domain, wildcard=True, mail=mail))


@api_view(["POST"])
@permission_classes([AllowAny])
def start(request):
    blocked = _guard(request)
    if blocked:
        return blocked
    try:
        cfg = setup.parse_config(request.data)
        setup.start(cfg, request.data.get("password", ""))
    except setup.SetupError as exc:
        return _setup_error(exc)
    return Response(setup.progress(include_log=True), status=202)


@api_view(["GET"])
@permission_classes([AllowAny])
def progress(request):
    return Response(setup.progress(include_log=_verified(request)))


@api_view(["POST"])
@permission_classes([AllowAny])
def reset(request):
    """Development only (WEBSUITE_SETUP_DRY_RUN=1): allow another simulated run."""
    if not setup.is_dry_run():
        return error_response("not_found", status=404)
    setup.reset_dry_run()
    return Response({"reset": True})
