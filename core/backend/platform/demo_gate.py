"""
Die Tür für Demo-Konten auf einer Demo-Instanz (Core 1.3.7) - lesen ja, schreiben nur in Daten.

Auf einer öffentlichen Demo kennt jeder die Passwörter der Demo-Konten. Damit niemand die Demo
übernimmt, gilt für diese Konten (`platform/demo.py` `demo_locked`) eine **Erlaubnisliste**:

- **Lesen** (`GET`, `HEAD`, `OPTIONS`) überall - auch die Einstellungen eines Demo-Admins -, nur
  nicht die Django-Verwaltung unter `/admin`.
- **Schreiben** nur in den Daten der Module: `/api/db/…` (mit den Rechten je Tabelle), der Import
  (`/api/imports`, über dieselben Prüfungen, gebremst), die Router
  der Module und ihrer Erweiterungen, die nicht `session_only` sind, und die eigene Arbeit im Core
  (`WRITABLE`: Abmelden, Profilbild, eigene Einstellungen und Ansichten, Wahl des Unternehmens).

Alles andere endet mit 403: Schlüssel, Module (installieren, hochladen, an/aus, Store, Updates),
Verbindungen, Webhooks, Links, Gruppen und Konten, Unternehmen, Zusatzfelder, eigene Tabellen,
Begriffe, Sicherung zurückspielen, Passwort, die Verwaltung der Demo selbst - und außerhalb von `/api`
jedes Schreiben (MCP, OAuth, `/admin`). Was der Core neu bekommt, ist für Demo-Konten zu, bis es
hier steht. Dazu bricht `require_recent_login` für sie immer ab (`reauth.py`) - auch in Modulen.

Ohne `MODULSTACK_DEMO=1` und für den Betreiber (`createsuperuser`) gilt nichts davon.
"""

from django.http import JsonResponse

from .demo import demo_locked

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")

#: Was ein Demo-Konto im Core schreiben darf - nur die eigene Arbeit, nichts der Plattform.
WRITABLE = ("/api/auth/login", "/api/auth/logout", "/api/auth/link", "/api/auth/portal", "/api/auth/avatar",
            "/api/settings", "/api/views", "/api/companies/active", "/api/db",
            # Import (Core 1.3.8): ein Datenweg ueber die Pruefungen des Moduls, mit Bremse (`imports.py`).
            "/api/imports")


def _under(path: str, base: str) -> bool:
    return path == base or path.startswith(base.rstrip("/") + "/")


def _module_router(path: str) -> bool:
    """
    Ein Router eines Moduls (nicht des Core und seiner Erweiterungen), der nicht `session_only` ist -
    gezaehlt wird der, dem die Adresse gehoert (der laengste Praefix, wie in `module_gate`): ein Router
    mit `session_only` unter dem eines Moduls (`/crm/nextcloud` unter `/crm`) bleibt zu.
    """
    from .module_gate import router_for_path

    entry = router_for_path(path)
    return (entry is not None and not entry.session_only
            and entry.module != "core" and not entry.module.startswith("core."))


def allowed_for_demo(path: str, method: str) -> bool:
    if _under(path, "/admin"):
        return False
    if method in SAFE_METHODS:
        return True
    if not path.startswith("/api/"):
        return False
    # Ein Pfad des Core, der zugleich unter einem Modul-Präfix läge, gibt es nicht - Core zuerst.
    if any(_under(path, base) for base in WRITABLE):
        return True
    from .access import SESSION_ONLY

    if any(path.startswith(base) for base in SESSION_ONLY):
        return False
    return _module_router(path)


def refused() -> JsonResponse:
    from core.backend.i18n import tr

    return JsonResponse({"detail": tr("In der Demo nicht möglich."), "demo": True}, status=403)


class DemoGateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if demo_locked(user) and not allowed_for_demo(request.path, request.method):
            return refused()
        return self.get_response(request)
