"""
OAuth 2.1 fuer den MCP-Endpunkt - damit claude.ai sich verbinden kann.

claude.ai nimmt keinen eingefuegten Schluessel; es meldet sich an, wie die
MCP-Spezifikation es beschreibt:

1. `/mcp` antwortet 401 und zeigt auf `/.well-known/oauth-protected-resource`
   (RFC 9728). Dort steht, wer Tokens ausstellt: dieser Server.
2. `/.well-known/oauth-authorization-server` (RFC 8414) nennt die Endpunkte.
3. `/oauth/register` (RFC 7591): claude.ai meldet sich als Client an.
4. `/oauth/authorize`: der Benutzer meldet sich an und gibt frei - mit der Wahl
   „lesen und schreiben" oder „nur lesen".
5. `/oauth/token`: Code gegen Token, abgesichert mit PKCE (S256); spaeter
   Erneuerung ueber das Refresh-Token.

Das ausgestellte Token ist eine Zeile `ApiKey(kind="oauth")` und gilt nur fuer
`/mcp` (RFC 8707). In den Einstellungen erscheint es als verbundener Dienst
und laesst sich dort widerrufen.
"""

import base64
import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlparse

from django.conf import settings
from django.contrib.auth import authenticate, login
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt, csrf_protect

from .server import product_label, resource_url
from core.backend.platform.access import digest, new_secret, public_url
from core.backend.platform.models import ApiKey, OAuthClient, OAuthCode

ACCESS_LIFETIME = timedelta(hours=1)
REFRESH_LIFETIME = timedelta(days=30)
CODE_LIFETIME = timedelta(minutes=5)
SCOPES = (ApiKey.READ, ApiKey.WRITE)


def cors(response):
    """Die oeffentlichen Endpunkte duerfen auch Werkzeuge im Browser lesen."""
    response["Access-Control-Allow-Origin"] = "*"
    response["Access-Control-Allow-Headers"] = "Authorization, Content-Type, MCP-Protocol-Version"
    response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


def preflight(view):
    def wrapped(request, *args, **kwargs):
        if request.method == "OPTIONS":
            return cors(HttpResponse(status=204))
        return cors(view(request, *args, **kwargs))

    wrapped.__name__ = view.__name__
    return wrapped


# --- Metadaten ---------------------------------------------------------------


@preflight
def protected_resource(request, suffix=""):
    base = public_url(request)
    return JsonResponse({
        "resource": resource_url(request),
        "authorization_servers": [base],
        "scopes_supported": list(SCOPES),
        "bearer_methods_supported": ["header"],
        "resource_name": product_label(),
    })


@preflight
def authorization_server(request, suffix=""):
    base = public_url(request)
    return JsonResponse({
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "registration_endpoint": f"{base}/oauth/register",
        "scopes_supported": list(SCOPES),
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
    })


# --- Registrierung -------------------------------------------------------------


def redirect_allowed(uri: str) -> bool:
    """Nur HTTPS - oder localhost, fuer Werkzeuge auf dem eigenen Rechner."""
    parsed = urlparse(uri)
    if parsed.fragment:
        return False
    if parsed.scheme == "https" and parsed.netloc:
        return True
    return parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1")


def oauth_error(code: str, description: str, status=400):
    return JsonResponse({"error": code, "error_description": description}, status=status)


#: Registrieren ist offen (RFC 7591, so verbinden sich Claude & Co.) - darum mit Grenzen: so viele Clients je Adresse
#: und Stunde, so viele Ruecksprungadressen je Client, und unbenutzte Clients verschwinden nach einem Tag.
REGISTER_PER_HOUR = 20
MAX_REDIRECT_URIS = 5
MAX_REDIRECT_URI_LENGTH = 2000
UNUSED_CLIENT_LIFETIME = timedelta(days=1)


@csrf_exempt
@preflight
def register(request):
    from core.backend.accounts import throttle

    if request.method != "POST":
        return oauth_error("invalid_request", "Nur POST.", status=405)
    if throttle.too_often(f"oauth-register|{throttle.client_ip(request)}", REGISTER_PER_HOUR, timedelta(hours=1)):
        return oauth_error("invalid_request", "Zu viele Registrierungen - bitte später noch einmal.", status=429)
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return oauth_error("invalid_client_metadata", "Kein gültiges JSON.")
    uris = body.get("redirect_uris")
    if (not isinstance(uris, list) or not uris or len(uris) > MAX_REDIRECT_URIS
            or not all(isinstance(u, str) and len(u) <= MAX_REDIRECT_URI_LENGTH and redirect_allowed(u) for u in uris)):
        return oauth_error("invalid_redirect_uri",
                           f"redirect_uris: 1 bis {MAX_REDIRECT_URIS} HTTPS-Adressen mit höchstens {MAX_REDIRECT_URI_LENGTH} Zeichen.")
    # Was nie genutzt wurde (kein Code, kein Token), raeumt jede Registrierung mit weg.
    OAuthClient.objects.filter(created_at__lt=timezone.now() - UNUSED_CLIENT_LIFETIME, tokens__isnull=True,
                               oauthcode__isnull=True).delete()
    client = OAuthClient.objects.create(
        client_id="msc_" + secrets.token_urlsafe(16),
        name=str(body.get("client_name") or "")[:200],
        redirect_uris=uris,
    )
    return JsonResponse({
        "client_id": client.client_id,
        "client_id_issued_at": int(client.created_at.timestamp()),
        "client_name": client.name,
        "redirect_uris": client.redirect_uris,
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }, status=201)


# --- Freigabe ------------------------------------------------------------------


def wanted_scope(raw: str | None) -> str:
    """„read" allein heisst nur lesen; alles andere - auch nichts - heisst lesen und schreiben."""
    parts = set((raw or "").split())
    return ApiKey.READ if parts == {ApiKey.READ} else ApiKey.WRITE


def back_to_client(redirect_uri: str, **params) -> HttpResponseRedirect:
    joiner = "&" if urlparse(redirect_uri).query else "?"
    clean = {k: v for k, v in params.items() if v}
    return HttpResponseRedirect(f"{redirect_uri}{joiner}{urlencode(clean)}")


@csrf_protect
def authorize(request):
    params = request.GET if request.method == "GET" else request.POST
    client = OAuthClient.objects.filter(client_id=params.get("client_id", "")).first()
    redirect_uri = params.get("redirect_uri", "")

    # Ohne gueltigen Client oder mit fremder Ruecksprungadresse wird nirgendwohin
    # weitergeleitet - sonst liesse sich der Server als offene Weiterleitung missbrauchen.
    if client is None or redirect_uri not in client.redirect_uris:
        return render(request, "mcp/authorize.html", {"fatal": "Unbekannter Dienst oder ungültige Rücksprungadresse.", "product": product_label()}, status=400)

    state = params.get("state", "")
    if params.get("response_type") != "code":
        return back_to_client(redirect_uri, error="unsupported_response_type", state=state)
    challenge = params.get("code_challenge", "")
    if not challenge or params.get("code_challenge_method") != "S256":
        return back_to_client(redirect_uri, error="invalid_request", error_description="PKCE (S256) ist Pflicht.", state=state)
    resource = params.get("resource", "")
    if resource and resource.rstrip("/") != resource_url(request):
        return back_to_client(redirect_uri, error="invalid_target", state=state)

    context = {
        "client_name": client.name or "Ein Dienst",
        "client_host": urlparse(redirect_uri).hostname,
        "scope": wanted_scope(params.get("scope")),
        "hidden": {k: params.get(k, "") for k in (
            "client_id", "redirect_uri", "response_type", "code_challenge",
            "code_challenge_method", "state", "scope", "resource",
        )},
        "user": request.user if request.user.is_authenticated else None,
        "product": product_label(),
    }
    # Mit Anmeldedienst (OIDC) geht es auch hier ohne Passwort: dorthin und mit
    # einer Sitzung zurück auf genau diese Seite.
    from core.backend.accounts.login_providers import active_config

    oidc = active_config("oidc")
    if oidc and context["user"] is None and request.method == "GET":
        # Der Name des Anbieters kommt aus dem Produkt (`oidc.name`, WebSuite: „Libre Workspace“).
        name = settings.MODULSTACK_OIDC.get("NAME") or "dem Anmeldedienst"
        context["oidc_label"] = oidc.get("label") or f"Mit {name} anmelden"
        context["oidc_url"] = "/api/auth/oidc/login?" + urlencode({"next": request.get_full_path()})
    # Ein Zugang fuer einen Dienst (mit Schreibrecht und Refresh-Token) nur mit frischer Anmeldung -
    # wie ein Schluessel unter Einstellungen (Sicherheits-Review w3 vom 21.10.2026, F3).
    from core.backend.accounts.reauth import is_fresh

    stale = context["user"] is not None and not is_fresh(request)
    context["needs_reauth"] = stale
    if stale and not context["user"].has_usable_password() and oidc:
        context["reauth_oidc_url"] = "/api/auth/oidc/login?" + urlencode(
            {"reauth": "true", "next": request.get_full_path()})

    if request.method == "GET":
        return render(request, "mcp/authorize.html", context)

    if params.get("decision") != "allow":
        return back_to_client(redirect_uri, error="access_denied", state=state)

    user = request.user if request.user.is_authenticated else None
    if user is not None and stale:
        from core.backend.accounts import throttle
        from core.backend.accounts.reauth import mark_fresh

        if not user.has_usable_password():
            return render(request, "mcp/authorize.html",
                          {**context, "error": "Bitte zuerst beim Anmeldedienst noch einmal anmelden."}, status=403)
        if throttle.blocked(request, user.get_username()):
            return render(request, "mcp/authorize.html", {**context, "error": throttle.message()}, status=429)
        if not user.check_password(params.get("password") or ""):
            throttle.failed(request, user.get_username())
            return render(request, "mcp/authorize.html", {**context, "error": "Das Passwort stimmt nicht."}, status=403)
        throttle.succeeded(request, user.get_username())
        mark_fresh(request)
    if user is None:
        from core.backend.accounts import throttle

        if throttle.blocked(request, (params.get("username") or "").strip()):
            return render(request, "mcp/authorize.html", {**context, "error": throttle.message()}, status=429)
        username = (params.get("username") or "").strip()
        user = authenticate(request, username=username, password=params.get("password") or "")
        if user is not None:
            from core.backend.platform.models import is_service_account
            from core.backend.platform.portal import portal_account

            # Wie `/api/auth/login`: ein Dienstkonto bekommt nie eine Sitzung, ein Portal-Zugang verbindet keine
            # Dienste - dieselbe Antwort wie ein falsches Passwort, damit niemand erfaehrt, dass es stimmte.
            if is_service_account(user) or portal_account(user) is not None:
                throttle.failed(request, username)
                user = None
        if user is None:
            return render(request, "mcp/authorize.html", {**context, "error": "Benutzername oder Passwort stimmt nicht."}, status=401)
        # Mit zweitem Faktor (Core 1.3.8) reicht das Passwort hier nicht - erst in der App anmelden,
        # dann gilt die Sitzung (`accounts/two_factor.py`).
        from core.backend.accounts import two_factor

        if two_factor.enabled(user):
            return render(request, "mcp/authorize.html",
                          {**context, "error": "Dieses Konto hat einen zweiten Faktor - bitte zuerst in der App anmelden, "
                                               "dann diese Seite neu laden."}, status=403)
        fresh_login = True
    else:
        fresh_login = False

    # Ein Zugang fuer einen Dienst liest alles, was das Konto sieht - nur mit dem Recht
    # „Daten exportieren“ (`core.export`), wie ein Schluessel unter Einstellungen. Geprueft vor dem Anmelden:
    # ohne das Recht entsteht keine Sitzung.
    from core.backend.platform.exports import can_export, log_export

    if not can_export(user):
        return render(request, "mcp/authorize.html",
                      {**context, "user": user, "needs_reauth": False,
                       "error": "Einen Dienst verbinden darf nur, wer das Recht „Daten exportieren“ hat - "
                                "ein Administrator vergibt es unter Einstellungen → Organisation → Gruppen und Rechte."}, status=403)
    if fresh_login:
        login(request, user)

    scope = params.get("granted_scope")
    scope = scope if scope in SCOPES else context["scope"]
    code = secrets.token_urlsafe(32)
    OAuthCode.objects.create(
        code_hash=digest(code), client=client, user=user, redirect_uri=redirect_uri,
        code_challenge=challenge, scope=scope, resource=resource or resource_url(request),
        expires_at=timezone.now() + CODE_LIFETIME,
    )
    log_export(user, "mcp", scope=scope, client=(client.name or "")[:80])
    return back_to_client(redirect_uri, code=code, state=state, iss=public_url(request))


# --- Token ---------------------------------------------------------------------


def pkce_matches(verifier: str, challenge: str) -> bool:
    hashed = hashlib.sha256(verifier.encode()).digest()
    computed = base64.urlsafe_b64encode(hashed).rstrip(b"=").decode()
    return secrets.compare_digest(computed, challenge)


def token_response(key: ApiKey, access: str, refresh: str):
    response = JsonResponse({
        "access_token": access,
        "token_type": "Bearer",
        "expires_in": int(ACCESS_LIFETIME.total_seconds()),
        "refresh_token": refresh,
        "scope": key.scope,
    })
    response["Cache-Control"] = "no-store"
    return response


def issue(key: ApiKey) -> tuple[str, str]:
    """Neue Geheimnisse fuer einen Zugang - beim Ausstellen und bei jeder Erneuerung."""
    access, refresh = new_secret(), new_secret()
    now = timezone.now()
    key.prefix = access[:10]
    key.key_hash = digest(access)
    key.refresh_hash = digest(refresh)
    key.expires_at = now + ACCESS_LIFETIME
    key.refresh_expires_at = now + REFRESH_LIFETIME
    key.save()
    return access, refresh


@csrf_exempt
@preflight
def token(request):
    if request.method != "POST":
        return oauth_error("invalid_request", "Nur POST.", status=405)
    data = request.POST
    if not data and request.body and request.content_type == "application/json":
        try:
            data = json.loads(request.body)
        except ValueError:
            return oauth_error("invalid_request", "Kein gültiges JSON.")
    grant = data.get("grant_type")
    client_id = data.get("client_id", "")

    if grant == "authorization_code":
        code = OAuthCode.objects.select_related("client", "user").filter(code_hash=digest(data.get("code", ""))).first()
        if code is None:
            return oauth_error("invalid_grant", "Unbekannter oder schon benutzter Code.")
        # Ein Code gilt genau einmal - auch wenn der Rest gleich scheitert.
        code.delete()
        if code.expires_at <= timezone.now():
            return oauth_error("invalid_grant", "Der Code ist abgelaufen.")
        if code.client_id != client_id or code.redirect_uri != data.get("redirect_uri", ""):
            return oauth_error("invalid_grant", "Client oder Rücksprungadresse passen nicht.")
        if not pkce_matches(data.get("code_verifier", ""), code.code_challenge):
            return oauth_error("invalid_grant", "PKCE-Prüfung fehlgeschlagen.")
        resource = data.get("resource", "")
        if resource and resource.rstrip("/") != code.resource.rstrip("/"):
            return oauth_error("invalid_target", "Anderes Ziel als bei der Freigabe.")
        key = ApiKey(
            user=code.user, name=code.client.name or "Verbundener Dienst", kind=ApiKey.OAUTH,
            scope=code.scope, client=code.client, resource=code.resource,
        )
        access, refresh = issue(key)
        return token_response(key, access, refresh)

    if grant == "refresh_token":
        key = ApiKey.objects.select_related("client").filter(
            # Feldname refresh_token, kein Wert (gepruefter Fehlalarm von gitleaks, 6.11.2026).
            refresh_hash=digest(data.get("refresh_token", "")), kind=ApiKey.OAUTH, revoked_at__isnull=True,  # gitleaks:allow
        ).first()
        if key is None or key.client_id != client_id:
            return oauth_error("invalid_grant", "Unbekanntes Refresh-Token.")
        if not key.refresh_expires_at or key.refresh_expires_at <= timezone.now():
            return oauth_error("invalid_grant", "Das Refresh-Token ist abgelaufen.")
        if not key.user.is_active:
            return oauth_error("invalid_grant", "Das Konto ist deaktiviert.")
        access, refresh = issue(key)
        return token_response(key, access, refresh)

    return oauth_error("unsupported_grant_type", "Nur authorization_code und refresh_token.")
