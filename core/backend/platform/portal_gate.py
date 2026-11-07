"""
Die Tür für Portal-Konten (Core 1.3) - alles zu, ausser dem Freigegebenen.

Ein Portal-Konto (`PortalAccount`) erreicht:

- Anmelden, Abmelden, „wer bin ich“, das eigene Passwort, die Anmeldeseite (`AUTH_PATHS`)
  und das Logo (`/api/brand`, ohnehin ohne Anmeldung lesbar),
- die Router **seines** Moduls und dessen Erweiterungen, die mit `portal=True` angemeldet sind - dazu
  die Erweiterungen anderer Module, die sein Modul in `depends_on` nennen und die Berechtigung `portal`
  haben (`portal.serves_portal`, Core 1.3.8).

Alles andere endet mit 403: `/api/db`, Einstellungen, Sicherung, Module, Schlüssel - und
ausserhalb von `/api` auch Admin, Doku, MCP und OAuth. Die Liste ist eine Erlaubnisliste:
was ein neues Core-Endpunkt hinzufügt, ist für Portal-Konten zu, bis es hier steht.

Schlüssel (`Authorization: Bearer`) gelten für Portal-Konten nicht (`access.find_key`), also
reicht es, hier auf die Sitzung zu schauen.
"""

from django.http import JsonResponse

from core.backend.registry import ROUTERS

from .portal import portal_account, serves_portal

AUTH_PATHS = (
    "/api/auth/me", "/api/auth/logout", "/api/auth/password", "/api/auth/login", "/api/auth/config",
    "/api/auth/password-reset", "/api/auth/password-reset/confirm",
    # Das eigene Profilbild (`accounts/avatar_api.py`) - auch Kunden haben eines.
    "/api/auth/avatar",
    # Der Anmeldelink (`portal.user_for_link`) - ein Kunde öffnet ihn auch, wenn er schon angemeldet ist.
    "/api/auth/link",
    # Noch einmal anmelden vor Heiklem (`accounts/reauth.py`) - etwa, wenn ein Portal-Admin einen Zugang
    # anlegt (Kunden-Portal 0.5). Prüft nur das eigene Passwort, mit Bremse.
    "/api/auth/reauth",
)
#: Der zweite Faktor (Core 1.3.8, `accounts/two_factor_api.py`) - einrichten, bestätigen, anmelden.
AUTH_PREFIXES = ("/api/auth/2fa",)
# Die eigenen Begriffe der Instanz (`terms_api.py`) - der Kunde sieht dieselben Woerter wie das Team.
READ_ONLY_PATHS = ("/api/brand", "/api/modules/enabled", "/api/i18n/overrides")
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def _under(path: str, base: str) -> bool:
    return path == base or path.startswith(base + "/")


def allowed_for_portal(path: str, method: str, module: str) -> bool:
    if any(path == p for p in AUTH_PATHS) or any(_under(path, p) for p in AUTH_PREFIXES):
        return True
    if method in SAFE_METHODS and any(_under(path, p) for p in READ_ONLY_PATHS):
        return True
    # Die Router des eigenen Moduls - und seiner Erweiterungen (`kundenportal.projekte`), die
    # ebenso `portal=True` anmelden und die Berechtigung `portal` in ihrer `extension.json` nennen.
    return any(
        entry.portal
        and serves_portal(entry.module, module)
        and _under(path, f"/api{entry.prefix}")
        for entry in ROUTERS
    )


def refused() -> JsonResponse:
    from core.backend.i18n import tr

    return JsonResponse({"detail": tr("Mit diesem Zugang nicht erreichbar."), "portal": True}, status=403)


class PortalGateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        account = portal_account(getattr(request, "user", None))
        if account is not None and not allowed_for_portal(request.path, request.method, account.module):
            return refused()
        return self.get_response(request)
