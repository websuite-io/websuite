"""
Anmelden, abmelden, wer bin ich.

Plattform, nicht Modul: ein CRM ohne Anmeldung gibt es so wenig wie eine
Skriptuebung ohne. Dasselbe gilt fuer den Passwortwechsel - er lag bis zum
Umbau nach dem White Paper im Modul `scripts`. Lag bis zum Umbau in der Fach-App - haette man die entfernt,
waere der Anmeldeendpunkt mitgegangen.
"""

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from ninja import Body, Router
from ninja.decorators import decorate_view
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr

auth_router = Router(auth=None)


@auth_router.post("/login")
@decorate_view(csrf_protect)
def login_view(request, body: dict = Body(...)):
    """
    Session cookie, not a token.

    Frontend and API sit behind one proxy on one origin, so the cookie the
    browser already handles is enough - nothing to store, nothing to refresh,
    nothing to leak out of localStorage.
    """
    from django.contrib.auth import authenticate

    from core.backend.accounts import throttle

    username = (body.get("username") or "").strip()
    if throttle.blocked(request, username):
        raise HttpError(429, throttle.message())
    user = authenticate(request, username=username, password=body.get("password") or "")
    if user is not None:
        from core.backend.platform.portal_brand import host_allows

        # Ein Portal-Zugang von A meldet sich nicht im Portal von B an (Core 1.3.5, Stufe 4) - dieselbe
        # Antwort wie ein falsches Passwort, damit niemand erfährt, wem ein Zugang gehört.
        if not host_allows(request, user):
            throttle.failed(request, username)
            user = None
    if user is None:
        raise HttpError(401, tr("Benutzername oder Passwort stimmt nicht."))
    return finish_login(request, user)


def finish_login(request, user, backend: str = ""):
    """
    Der erste Faktor stimmt (Passwort, Anmeldelink, Code per Mail): anmelden - oder, wenn das Konto
    einen zweiten Faktor hat (Core 1.3.8, `two_factor.py`), nur die Anmeldung offen halten und
    `{"two_factor": true}` antworten; den Rest erledigt `POST /api/auth/2fa/verify`.
    """
    from django.contrib.auth import login

    from core.backend.accounts import two_factor
    from core.backend.accounts.reauth import mark_fresh

    from core.backend.platform.models import is_service_account

    # Ein Dienstkonto (Core 1.3.8) spricht nur mit API-Schluessel - nie eine Sitzung im Browser.
    if is_service_account(user):
        raise HttpError(401, tr("Benutzername oder Passwort stimmt nicht."))
    backend = backend or getattr(user, "backend", "") or "django.contrib.auth.backends.ModelBackend"
    if two_factor.enabled(user):
        two_factor.hold(request, user, backend)
        return {"two_factor": True}
    login(request, user, backend=backend)
    mark_fresh(request)
    return me_view(request)


@auth_router.post("/link")
@decorate_view(csrf_protect)
def link_view(request, body: dict = Body(...)):
    """
    Mit dem Anmeldelink eines Portal-Kontos anmelden (`platform/portal.py` `user_for_link`).

    Wie `/login`: CSRF (Login-CSRF) und die Bremse gegen Raten - je Adresse, unter einem festen
    Namen, weil es keinen Benutzernamen gibt. Die Antwort sagt nie, warum ein Link nicht gilt.
    """
    from core.backend.accounts import throttle
    from core.backend.platform.portal import user_for_link

    if throttle.blocked(request, LINK_THROTTLE):
        raise HttpError(429, throttle.message())
    from core.backend.platform.portal_brand import host_allows

    user = user_for_link(str(body.get("secret") or ""))
    if user is not None and not host_allows(request, user):
        user = None
    if user is None:
        throttle.failed(request, LINK_THROTTLE)
        raise HttpError(401, tr("Dieser Anmeldelink gilt nicht (mehr). Bitte einen neuen anfordern."))
    return finish_login(request, user, "django.contrib.auth.backends.ModelBackend")


#: Unter diesem Namen zählt die Bremse Fehlversuche mit Anmeldelinks.
LINK_THROTTLE = "#anmeldelink"


# --- Portal: erst die Adresse, dann Passwort oder Code (Kunden-Portal 0.5, `portal_login.py`) ---------


@auth_router.post("/portal/start")
@decorate_view(csrf_protect)
def portal_start(request, body: dict = Body(...)):
    """
    Der erste Schritt: die E-Mail-Adresse. Antwortet mit dem zweiten (`password`, `code` oder
    `set_password`) - für unbekannte Adressen genau wie für Zugänge ohne Passwort, nur ohne Mail.
    """
    from core.backend.accounts import portal_login, throttle

    ip = throttle.ip_key(request)
    if throttle.too_often(f"portal-start:{ip}", portal_login.START_LIMIT, portal_login.START_WINDOW):
        raise HttpError(429, tr("Zu viele Anfragen. Bitte in 15 Minuten noch einmal."))
    address = portal_login.normalize(body.get("email"))
    if not address:
        raise HttpError(400, tr("Bitte die E-Mail-Adresse eingeben."))
    user = portal_login.find_account(request, address)
    step = portal_login.step_for(request, user)
    if step == portal_login.CODE:
        # Gezählt wird jede Anfrage nach einem Code - gleich, ob es den Zugang gibt; `|` zählt beide.
        if (throttle.too_often(f"portal-code:{address.lower()}", portal_login.SEND_LIMIT, portal_login.SEND_WINDOW)
                | throttle.too_often(f"portal-code-ip:{ip}", portal_login.SEND_IP_LIMIT, portal_login.SEND_WINDOW)):
            raise HttpError(429, tr("Zu viele Codes angefordert. Bitte in einer Stunde noch einmal."))
        portal_login.send_code(user)
        return {"step": step, "minutes": portal_login.CODE_MINUTES, "resend_after": portal_login.RESEND_SECONDS}
    return {"step": step}


@auth_router.post("/portal/password")
@decorate_view(csrf_protect)
def portal_password(request, body: dict = Body(...)):
    """Der zweite Schritt mit Passwort - wie `/login`, nur mit der Adresse statt des Benutzernamens."""
    from django.contrib.auth import authenticate

    from core.backend.accounts import portal_login, throttle

    address = portal_login.normalize(body.get("email"))
    if throttle.blocked(request, address):
        raise HttpError(429, throttle.message())
    found = portal_login.find_account(request, address)
    # Auch ohne Konto prüft Django ein Passwort (gleiche Zeit) und zählt den Fehlversuch.
    user = authenticate(request, username=found.get_username() if found else address,
                        password=str(body.get("password") or ""))
    if user is not None:
        from core.backend.platform.portal_brand import host_allows

        # Ein Zugang eines anderen Unternehmens: dieselbe Antwort wie ein falsches Passwort (wie `/login`).
        if not host_allows(request, user):
            throttle.failed(request, address)
            user = None
    if user is None:
        raise HttpError(401, tr("E-Mail-Adresse oder Passwort stimmt nicht."))
    return finish_login(request, user)


@auth_router.post("/portal/code")
@decorate_view(csrf_protect)
def portal_code(request, body: dict = Body(...)):
    """Der zweite Schritt mit Code - einmal, höchstens fünf Versuche je Code, Bremse je Adresse."""
    from core.backend.accounts import portal_login, throttle
    from core.backend.platform.portal import is_portal

    address = portal_login.normalize(body.get("email"))
    name = portal_login.throttle_name(address)
    if throttle.blocked(request, name):
        raise HttpError(429, throttle.message())
    code = "".join(str(body.get("code") or "").split())[:12]
    user = portal_login.find_account(request, address)
    ok = (user is not None and is_portal(user) and not user.has_usable_password()
          and portal_login.code_allowed(request) and not portal_login.code_locked(user)
          and portal_login.check_code(user, code))
    if not ok:
        throttle.failed(request, name)
        if user is not None:
            portal_login.count_failure(user)
        raise HttpError(401, tr("Der Code stimmt nicht oder gilt nicht mehr."))
    throttle.succeeded(request, name)
    # Der Code per Mail ersetzt den zweiten Faktor nicht - er beweist nur das Postfach (`two_factor.py`).
    return finish_login(request, user, "django.contrib.auth.backends.ModelBackend")


@auth_router.get("/config")
@decorate_view(ensure_csrf_cookie)
def config_view(request):
    """Fuer die Anmeldeseite, vor dem Anmelden: gibt es den Knopf fuer den Anmeldedienst - und ist
    das eine Vorabversion (`channel`), vor der die Seite warnt?"""
    from django.conf import settings

    from core.backend.accounts.login_providers import active_config
    from core.backend.accounts.password_reset import enabled

    # Der Knopf fuer den Anmeldedienst - nur, wenn seine Erweiterung (`core.oidc`) an und er
    # eingerichtet ist.
    from core.backend.platform.portal_brand import company_for_host

    # `portal`: die Seite läuft unter der Portal-Adresse eines Unternehmens - dann meldet sie in zwei
    # Schritten an (E-Mail, dann Passwort oder Code; `portal_login.py`), wie unter `/login?portal`.
    from core.backend.platform.edition import edition_status

    # Nur die Edition (Community oder Business) - kein Kunde, keine Lizenz, kein Schluessel.
    return {"local": True, "oidc": active_config("oidc"), "password_reset": enabled(), "channel": settings.CHANNEL,
            "portal": company_for_host(request) is not None, "edition": edition_status(settings.DATA_DIR)["edition"]}


@auth_router.post("/password-reset")
def password_reset(request, body: dict = Body(...)):
    """Passwort vergessen - immer dieselbe Antwort, ob es das Konto gibt oder nicht; Bremse je Adresse."""
    from core.backend.accounts import password_reset, throttle

    # Bremse je Adresse - gezaehlt wird jede Anfrage, gleich ob es das Konto gibt.
    if throttle.too_often(f"password-reset:{throttle.ip_key(request)}", password_reset.IP_LIMIT,
                          password_reset.IP_WINDOW):
        raise HttpError(429, tr("Zu viele Anfragen. Bitte in 15 Minuten noch einmal."))
    password_reset.request_reset(str(body.get("login") or ""))
    return {"ok": True}


@auth_router.post("/password-reset/confirm")
def password_reset_confirm(request, body: dict = Body(...)):
    from core.backend.accounts.password_reset import ResetError, confirm_reset

    try:
        user = confirm_reset(str(body.get("uid") or ""), str(body.get("token") or ""), str(body.get("new_password") or ""))
    except ResetError as error:
        raise HttpError(400, str(error)) from error
    return {"ok": True, "username": user.get_username()}


@auth_router.post("/logout", auth=django_auth)
def logout_view(request):
    from django.contrib.auth import logout

    logout(request)
    return {"ok": True}


@auth_router.get("/me", auth=django_auth)
def me_view(request):
    from core.backend.platform.portal import active_previews, portal_account

    from core.backend.accounts import reauth
    from core.backend.accounts.avatar_api import avatar_url
    from core.backend.platform.exports import can_export
    from core.backend.registry.rights import rights_of

    account = portal_account(request.user)
    return {
        "id": str(request.user.pk),
        "email": request.user.email or request.user.get_username(),
        "username": request.user.get_username(),
        # Fuer die Oberflaeche: was nur Administratoren sehen (Module verwalten,
        # Serverwerte im Dashboard). Geprueft wird trotzdem an jedem Endpunkt.
        "is_staff": bool(request.user.is_staff),
        # Die Gruppen - aus Libre Workspace (OIDC) oder unter Einstellungen → Gruppen.
        "groups": sorted(request.user.groups.values_list("name", flat=True)),
        "first_name": request.user.first_name,
        "last_name": request.user.last_name,
        # Ein Portal-Konto (Kunde): die Huelle zeigt nur das Portal dieses Moduls.
        "portal": {"module": account.module} if account else None,
        # Ein Konto des Teams in der Kundenansicht (`portal.start_preview`): die Module, deren Portal
        # es gerade so sieht wie der Kunde - die Hülle zeigt dort den Rahmen des Portals.
        "preview": active_previews(request) if account is None else [],
        # Wie man sich vor Heiklem noch einmal anmeldet (`accounts/reauth.py`).
        "reauth": reauth.method(request.user),
        # Rechte in Modulen (`registry/rights.py`) - die Oberflaeche blendet danach aus.
        "rights": sorted(rights_of(request.user)),
        # Daten exportieren (`platform/exports.py`) - Sicherung, Exporte, API-Schluessel nur damit.
        "can_export": can_export(request.user),
        # Das Profilbild (`avatar_api.py`) - `null` ohne; die Adresse wechselt mit dem Bild.
        "avatar": avatar_url(request.user),
        # Ohne Passwort (Portal-Konto mit Anmeldelink): das Portal bittet, eines festzulegen.
        "password_set": request.user.has_usable_password(),
        # Der zweite Faktor (Core 1.3.8): eingerichtet, verlangt, noch einzurichten.
        "two_factor": _two_factor(request.user),
    }


def _two_factor(user) -> dict:
    from core.backend.accounts import two_factor

    info = two_factor.status(user)
    return {key: info[key] for key in ("enabled", "required", "available", "setup_required")}


@auth_router.post("/reauth", auth=django_auth)
def reauth_view(request, body: dict = Body(...)):
    """Das Passwort noch einmal - danach gilt die Anmeldung 15 Minuten als frisch."""
    from core.backend.accounts import reauth

    from core.backend.accounts import throttle

    user = request.user
    if not user.has_usable_password():
        raise HttpError(400, tr("Dieses Konto meldet sich über den Anmeldedienst an."))
    if throttle.blocked(request, user.get_username()):
        raise HttpError(429, throttle.message())
    if not user.check_password(body.get("password") or ""):
        throttle.failed(request, user.get_username())
        raise HttpError(403, tr("Das Passwort stimmt nicht."))
    # Mit zweitem Faktor auch hier der Code - sonst reichte einer uebernommenen Sitzung das Passwort fuer Heikles.
    from core.backend.accounts import two_factor

    if two_factor.enabled(user):
        code = str(body.get("code") or "").strip()
        if not code:
            raise reauth.TwoFactorRequired()
        if two_factor.check(user, code) is None:
            throttle.failed(request, user.get_username())
            raise HttpError(403, tr("Der Code stimmt nicht."))
    throttle.succeeded(request, user.get_username())
    reauth.mark_fresh(request)
    return {"fresh_until": reauth.fresh_until(request)}


@auth_router.post("/password", auth=django_auth)
def change_password(request, body: dict = Body(...)):
    """
    Das alte Passwort wird abgefragt, obwohl die Sitzung gueltig ist.

    Es ist das Einzige, was zwischen einem geliehenen, entsperrten Browser und
    einem uebernommenen Konto steht.

    Fehlversuche zaehlen wie beim Anmelden (`throttle.py`) - mit mehreren Konten und einem
    Server im Netz gilt der fruehere Einbenutzerbetrieb nicht mehr.
    """
    from core.backend.accounts import throttle

    if throttle.blocked(request, request.user.get_username()):
        raise HttpError(429, throttle.message())
    # Ein Konto ohne Passwort (Anmeldelink) legt das erste fest, ohne ein altes zu kennen - aber nur
    # in einer frischen Sitzung: wer an einem fremden, offenen Browser sitzt, setzt keines.
    # Nur ein Portal-Konto (Anmeldelink): ein Konto aus dem Anmeldedienst hat auch kein Passwort, darf
    # sich aber nie eines setzen - sonst ginge es an Libre Workspace und seiner MFA vorbei
    # (Sicherheits-Review 25.10.2026).
    from core.backend.platform.portal import is_portal

    first = not request.user.has_usable_password() and is_portal(request.user)
    if first:
        from core.backend.accounts.reauth import is_fresh

        if not is_fresh(request):
            raise HttpError(403, tr("Bitte den Anmeldelink noch einmal öffnen, dann das Passwort festlegen."))
    elif not request.user.check_password(body.get("current_password") or ""):
        throttle.failed(request, request.user.get_username())
        raise HttpError(400, tr("Das aktuelle Passwort stimmt nicht."))

    new = body.get("new_password") or ""

    if not first and new == (body.get("current_password") or ""):
        raise HttpError(400, tr("Das neue Passwort ist das alte."))

    try:
        # Die Regeln stehen in AUTH_PASSWORD_VALIDATORS und damit an einem Ort -
        # samt Djangos eigenen Meldungen, die auf LANGUAGE_CODE='de' deutsch
        # sind.
        validate_password(new, request.user)
    except ValidationError as error:
        raise HttpError(400, " ".join(error.messages))

    request.user.set_password(new)
    request.user.save(update_fields=["password"])
    if is_portal(request.user):
        # Mit eigenem Passwort braucht es den Anmeldelink nicht mehr - er steht im Klartext in einer
        # Mail und gälte sonst für immer (Sicherheits-Review 25.10.2026).
        from core.backend.platform.portal import revoke_login_links

        revoke_login_links(request.user)

    # Ohne das fliegt man aus der eigenen Sitzung: `set_password` dreht den
    # Session-Hash, und der Erfolg saehe aus wie ein Rauswurf.
    update_session_auth_hash(request, request.user)

    return {"ok": True}
