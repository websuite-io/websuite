"""
Anmelden ueber einen OIDC-Anbieter - fuer WebSuite: Libre Workspace.

Ein Konto fuer alles: wer bei Libre Workspace angemeldet ist, ist es hier auch;
2FA, gesperrte Konten und Passwoerter verwaltet der Anbieter. Libre Workspace
bringt dafuer `django-oidc-provider` mit; der Client wird dort angelegt wie fuer
Nextcloud (`libre-workspace-add-oidc-client`). An Libre Workspace aendert sich
nichts.

Der Ablauf ist der Code-Flow mit PKCE (S256), `state` und `nonce`:

1. `GET /api/auth/oidc/login?next=/crm` - Zufallswerte in die Sitzung, weiter
   zum Anbieter.
2. Der Anbieter schickt zurueck an `GET /api/auth/oidc/callback?code=…&state=…`.
3. Der Server tauscht den Code gegen Tokens - direkt beim Anbieter, ueber TLS,
   mit Client-Geheimnis und PKCE-Verifier.
4. Wer es ist, sagt der Userinfo-Endpunkt mit dem Access-Token.

Keine Signaturpruefung des ID-Tokens, und das mit Absicht: er kommt nicht ueber
den Browser, sondern in Schritt 3 direkt vom Token-Endpunkt; dann darf die
TLS-Pruefung des Servers die Signatur ersetzen (OpenID Connect Core 1.0,
3.1.3.7, Punkt 6). Geprueft werden `iss`, `aud` und `nonce` - und dass `sub` im
Token und in Userinfo dieselbe ist. So braucht es keine JWT-Bibliothek.

Verknuepft wird ueber `sub` (`OidcIdentity`), nie ueber den Namen - siehe dort.
"""

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponseRedirect
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError

from core.backend.outbound import OutboundError, request as outbound
from core.backend.platform.access import public_url
from core.backend.i18n import tr

oidc_router = Router(auth=None)

SESSION_KEY = "oidc_pending"
#: So lange darf man beim Anbieter brauchen.
PENDING_SECONDS = 600
DISCOVERY_SECONDS = 3600
CALLBACK_PATH = "/api/auth/oidc/callback"


class OidcError(Exception):
    """Etwas, das der Benutzer auf der Anmeldeseite lesen soll."""


def config() -> dict | None:
    """Die Einstellungen - oder `None`, wenn OIDC nicht eingerichtet ist."""
    cfg = getattr(settings, "MODULSTACK_OIDC", {}) or {}
    if not (cfg.get("ISSUER") and cfg.get("CLIENT_ID") and cfg.get("CLIENT_SECRET")):
        return None
    return cfg


def _verify(cfg: dict) -> bool | str:
    return cfg.get("CA_BUNDLE") or True


def discovery(cfg: dict) -> dict:
    """Die Adressen des Anbieters, eine Stunde zwischengespeichert."""
    key = f"oidc:discovery:{cfg['ISSUER']}"
    meta = cache.get(key)
    if meta:
        return meta
    try:
        response = outbound(
            "GET", f"{cfg['ISSUER']}/.well-known/openid-configuration",
            purpose="core.oidc", verify=_verify(cfg),
        )
        meta = response.json()
    except (OutboundError, ValueError) as exc:
        raise OidcError(tr("Der Anmeldedienst ist nicht erreichbar ({exc}).", exc=exc)) from exc
    # Ein Anbieter, der sich anders nennt als eingestellt, ist nicht der eingestellte.
    if meta.get("issuer", "").rstrip("/") != cfg["ISSUER"]:
        raise OidcError(
            tr("Der Anmeldedienst nennt sich „{value}“, eingestellt ist „{ISSUER}“.", value=meta.get('issuer'), ISSUER=cfg['ISSUER'])
        )
    for field in ("authorization_endpoint", "token_endpoint", "userinfo_endpoint"):
        if not meta.get(field):
            raise OidcError(tr("Dem Anmeldedienst fehlt „{field}“.", field=field))
    cache.set(key, meta, DISCOVERY_SECONDS)
    return meta


def safe_next(value: str | None) -> str:
    """
    Nur ein Pfad dieser App - nie eine fremde Adresse (offene Weiterleitung). Ohne Steuer- und Leerzeichen: Tab und
    Zeilenumbruch entfernt der Browser aus einer Adresse, aus `/<Tab>/boese.example` wuerde `//boese.example`.
    """
    from django.utils.http import url_has_allowed_host_and_scheme

    if (not value or not value.startswith("/") or value.startswith("//") or "\\" in value
            or any(ord(c) <= 0x20 or ord(c) == 0x7F for c in value)
            or not url_has_allowed_host_and_scheme(value, allowed_hosts=set(), require_https=False)):
        return "/dashboard"
    return value


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _jwt_payload(token: str) -> dict:
    try:
        payload = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError) as exc:
        raise OidcError(tr("Der Anmeldedienst hat ein unlesbares ID-Token geschickt.")) from exc


def _fail(message: str) -> HttpResponseRedirect:
    return HttpResponseRedirect("/login?" + urlencode({"oidc_error": message}))


#: Die Seite, die das Popup der erneuten Anmeldung schliesst (`src/routes/bestaetigt`).
CONFIRMED_PAGE = "/bestaetigt"


def _fail_for(pending: dict | None, code: str, message: str) -> HttpResponseRedirect:
    """
    Scheitern. Eine erneute Anmeldung aus dem Popup geht zurueck auf `/bestaetigt` mit einem Code -
    das Popup meldet es dem Dialog und schliesst sich, statt die Anmeldeseite im Popup zu zeigen.
    Codes statt Texte: in der Adresse steht nichts vom Anmeldedienst.
    """
    target = (pending or {}).get("next", "")
    if (pending or {}).get("purpose") == "reauth" and (target == CONFIRMED_PAGE or target.startswith(CONFIRMED_PAGE + "?")):
        return HttpResponseRedirect(target + ("&" if "?" in target else "?") + urlencode({"fehler": code}))
    return _fail(message)


@oidc_router.get("/login")
def oidc_login(request, next: str = "/dashboard", reauth: bool = False, prompt: str = ""):
    """
    Zum Anmeldedienst. `reauth`: erneute Anmeldung fuer ein angemeldetes Konto - der Server
    verlangt dann `max_age=0` und prueft beim Rueckweg `auth_time` und das Konto (F4). `prompt`
    aus dem Browser allein entscheidet nichts (frueher `prompt=login`, gilt wie `reauth`).
    """
    reauth = reauth or prompt == "login"
    cfg = config()
    if cfg is None:
        raise HttpError(404, tr("Die Anmeldung über einen Anmeldedienst ist nicht eingerichtet."))
    try:
        meta = discovery(cfg)
    except OidcError as exc:
        return _fail(str(exc))

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    expected = request.user.pk if reauth and request.user.is_authenticated else None
    request.session[SESSION_KEY] = {
        "state": state,
        "nonce": nonce,
        "verifier": verifier,
        "next": safe_next(next),
        "at": time.time(),
        # Wofuer: Anmelden oder erneut anmelden - und wer erwartet wird. Serverseitig, nicht aus dem Browser.
        "purpose": "reauth" if expected else "login",
        "user_id": expected,
    }
    query = urlencode({
        "response_type": "code",
        "client_id": cfg["CLIENT_ID"],
        "redirect_uri": public_url(request) + CALLBACK_PATH,
        "scope": cfg["SCOPES"],
        "state": state,
        "nonce": nonce,
        "code_challenge": _b64url(hashlib.sha256(verifier.encode()).digest()),
        "code_challenge_method": "S256",
        # Erneut anmelden: der Anmeldedienst fragt noch einmal (auch mit laufender Sitzung dort) und
        # nennt den Zeitpunkt (`auth_time`, OIDC Core 3.1.2.1 `max_age`).
        **({"prompt": "login", "max_age": "0"} if expected else {}),
    })
    return HttpResponseRedirect(f"{meta['authorization_endpoint']}?{query}")


@oidc_router.get("/callback")
def oidc_callback(request, code: str = "", state: str = "", error: str = "", error_description: str = ""):
    cfg = config()
    if cfg is None:
        raise HttpError(404, tr("Die Anmeldung über einen Anmeldedienst ist nicht eingerichtet."))
    # Einmal und nur einmal: ein zweiter Aufruf mit demselben Code findet nichts mehr.
    pending = request.session.pop(SESSION_KEY, None)
    if error:
        return _fail_for(pending, "abgelehnt", f"Der Anmeldedienst hat abgelehnt: {error_description or error}.")
    if not pending or not state or not secrets.compare_digest(state, pending.get("state", "")):
        return _fail("Die Anmeldung passt nicht zu dieser Sitzung - bitte noch einmal.")
    if time.time() - pending.get("at", 0) > PENDING_SECONDS:
        return _fail_for(pending, "zeit", "Die Anmeldung hat zu lange gedauert - bitte noch einmal.")
    if not code:
        return _fail_for(pending, "dienst", "Der Anmeldedienst hat keinen Code geschickt.")

    try:
        meta = discovery(cfg)
        claims, id_token = _exchange(cfg, meta, request, code, pending)
        user = provision(cfg, meta["issuer"].rstrip("/"), claims)
    except OidcError as exc:
        return _fail_for(pending, "dienst", str(exc))

    from core.backend.accounts.reauth import mark_fresh, recent_auth_time

    # `auth_time` nur aus dem geprueften ID-Token, nie aus Userinfo.
    proven = recent_auth_time(id_token.get("auth_time"))
    if pending.get("purpose") == "reauth":
        if not request.user.is_authenticated or request.user.pk != pending.get("user_id") or user.pk != pending.get("user_id"):
            return _fail_for(pending, "konto", "Die erneute Anmeldung gehört zu einem anderen Konto.")
        if not proven:
            return _fail_for(pending, "nachweis", "Der Anmeldedienst hat die erneute Anmeldung nicht bestätigt.")
        mark_fresh(request)
        return HttpResponseRedirect(pending["next"])

    # Dieselbe Regel wie beim Passwort (`auth_api.login_view`): ein Portal-Zugang von A meldet sich
    # nicht im Portal von B an (Core 1.3.5, Stufe 4).
    from core.backend.platform.portal_brand import host_allows

    if not host_allows(request, user):
        return _fail_for(pending, "konto", tr("Dieses Konto meldet sich hier nicht an."))
    # Ein Dienstkonto (Core 1.3.8) meldet sich nie im Browser an - auch nicht ueber den Anmeldedienst.
    from core.backend.platform.models import is_service_account

    if is_service_account(user):
        return _fail_for(pending, "konto", tr("Dieses Konto meldet sich hier nicht an."))

    # Anmelden: eine stille Anmeldung beim Anmeldedienst (SSO) ist keine erneute Anmeldung - frisch
    # nur mit einem Nachweis, dass sich der Mensch gerade angemeldet hat (F4).
    request.modulstack_sso = True
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if proven:
        mark_fresh(request)
    return HttpResponseRedirect(pending["next"])


def _exchange(cfg: dict, meta: dict, request, code: str, pending: dict) -> tuple[dict, dict]:
    """Code gegen Tokens, dann Userinfo. Gibt die Claims und das gepruefte ID-Token zurueck."""
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": public_url(request) + CALLBACK_PATH,
        "code_verifier": pending["verifier"],
    }
    methods = meta.get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]
    kwargs: dict = {}
    if "client_secret_basic" in methods:
        kwargs["auth"] = (cfg["CLIENT_ID"], cfg["CLIENT_SECRET"])
    else:
        data.update(client_id=cfg["CLIENT_ID"], client_secret=cfg["CLIENT_SECRET"])
    try:
        tokens = outbound(
            "POST", meta["token_endpoint"], data=data, purpose="core.oidc", verify=_verify(cfg), **kwargs
        ).json()
    except (OutboundError, ValueError) as exc:
        raise OidcError(tr("Der Anmeldedienst hat den Code nicht angenommen.")) from exc

    access_token = tokens.get("access_token")
    id_token = tokens.get("id_token")
    if not access_token or not id_token:
        raise OidcError(tr("Der Anmeldedienst hat keine Tokens geschickt."))

    payload = _jwt_payload(id_token)
    audience = payload.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    if str(payload.get("iss", "")).rstrip("/") != meta["issuer"].rstrip("/"):
        raise OidcError(tr("Das ID-Token stammt von einem anderen Aussteller."))
    if cfg["CLIENT_ID"] not in audiences:
        raise OidcError(tr("Das ID-Token ist nicht für diese App ausgestellt."))
    if not secrets.compare_digest(str(payload.get("nonce", "")), pending["nonce"]):
        raise OidcError(tr("Das ID-Token passt nicht zu dieser Anmeldung."))
    # Ohne `exp` kein gueltiges ID-Token (OIDC Core 3.1.3.7) - vorher wurde die Pruefung dann
    # uebersprungen.
    try:
        expires = float(payload["exp"])
    except (KeyError, TypeError, ValueError):
        raise OidcError(tr("Das ID-Token ist abgelaufen.")) from None
    if expires < time.time() - 60:
        raise OidcError(tr("Das ID-Token ist abgelaufen."))

    try:
        claims = outbound(
            "GET", meta["userinfo_endpoint"], headers={"Authorization": f"Bearer {access_token}"},
            purpose="core.oidc", verify=_verify(cfg),
        ).json()
    except (OutboundError, ValueError) as exc:
        raise OidcError(tr("Der Anmeldedienst hat nicht gesagt, wer angemeldet ist.")) from exc
    if not claims.get("sub") or str(claims["sub"]) != str(payload.get("sub")):
        raise OidcError(tr("Die Angaben des Anmeldedienstes widersprechen sich."))
    # Was nur im ID-Token steht (Libre Workspace legt die Claims auch dort ab), gilt mit. Fuer
    # Sicherheitsangaben (`auth_time`) zaehlt nur das ID-Token selbst (zweiter Wert).
    return {**payload, **claims}, payload


def _username(claims: dict) -> str:
    raw = str(claims.get("preferred_username") or claims.get("nickname") or claims["sub"])
    allowed = "".join(c for c in raw if c.isalnum() or c in "@.+-_")
    return (allowed or f"oidc-{claims['sub']}")[:150]


def is_admin(cfg: dict, claims: dict) -> bool:
    groups = claims.get("groups") or []
    return claims.get("admin") is True or cfg["ADMIN_GROUP"] in groups


@transaction.atomic
def provision(cfg: dict, issuer: str, claims: dict):
    """
    Das Konto zu diesen Claims - beim ersten Mal angelegt, danach nachgefuehrt.

    Der Anbieter ist die Quelle: Name, E-Mail, Gruppen und ob jemand
    Administrator ist, kommen bei jeder Anmeldung neu. Ein lokales Passwort
    hat so ein Konto nicht.
    """
    from core.backend.platform.models import OidcIdentity

    User = get_user_model()
    subject = str(claims["sub"])
    identity = OidcIdentity.objects.select_related("user").filter(issuer=issuer, subject=subject).first()
    if identity:
        user = identity.user
    else:
        username = _username(claims)
        if User.objects.filter(username=username).exists():
            raise OidcError(
                tr("Ein Konto „{username}“ gibt es hier schon. Ein Administrator kann es im Admin unter „Oidc identities“ verknüpfen (Kennung beim Anmeldedienst: {subject}).", username=username, subject=subject)
            )
        user = User(username=username)
        user.set_unusable_password()
        user.save()
        identity = OidcIdentity.objects.create(user=user, issuer=issuer, subject=subject)

    if not user.is_active:
        raise OidcError(tr("Dieses Konto ist hier gesperrt."))

    user.email = str(claims.get("email") or user.email)[:254]
    user.first_name = str(claims.get("given_name") or user.first_name)[:150]
    user.last_name = str(claims.get("family_name") or user.last_name)[:150]
    user.is_staff = is_admin(cfg, claims)
    user.save()

    names = sorted({str(g)[:150] for g in (claims.get("groups") or []) if str(g).strip()})
    user.groups.set([Group.objects.get_or_create(name=name)[0] for name in names])

    identity.last_login_at = timezone.now()
    identity.save(update_fields=["last_login_at"])
    return user


def public_config() -> dict | None:
    """Was die Anmeldeseite wissen darf: wie der Knopf heisst - `None`, solange nicht eingerichtet."""
    cfg = config()
    return {"label": cfg["LABEL"]} if cfg else None
