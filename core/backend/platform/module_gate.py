"""
Die Tuer fuer abgeschaltete Module - eine Stelle fuer alle Anfragen an `/api`.

Ein abgeschaltetes Modul bleibt geladen (siehe `registry/state.py`): seine
Tabellen stehen in der Registry, seine Router sind eingehaengt. Was es
unerreichbar macht, ist diese Middleware. Sie kennt zwei Arten von Pfaden:

- `/api/db/<tabelle>` - die Tabelle gehoert dem Modul, das sie angemeldet hat
  (`TABLE_OWNERS`)
- `/api/<prefix>…` - ein Router, den ein Modul angemeldet hat (`ROUTERS`)
- `/api/export/<tabelle>` und `/api/imports/<name>/…` - Wege des Core zu den Daten eines Moduls:
  der Export gehoert dem Modul der Tabelle (`TABLE_OWNERS`), ein Import dem, das ihn angemeldet
  hat (`IMPORTS`). Die Endpunkte pruefen es zusaetzlich selbst (`module_usable`).

Die Antwort ist ein 404 mit dem Kopf `X-Modulstack-Module-Disabled: <name>`.

Ist ein Modul nur fuer bestimmte Gruppen freigegeben (`registry/access.py`),
weist die Tuer alle anderen mit 403 ab - Administratoren nie. Ein Router mit
`everyone=True` gilt trotzdem fuer jedes angemeldete Konto (die Anmeldung prueft
django-ninja).

Ein oeffentlicher Router (`register_router(..., public=True)`) gilt fuer alle,
auch ohne Anmeldung; abgeschaltet ist er trotzdem zu. Weil django-ninja CSRF nur
zusammen mit der Sitzung prueft, prueft die Tuer es hier fuer jede schreibende
Anfrage - und setzt bei jedem Lesen den Keks, damit die Seite das Zeichen hat.
Ausnahme: ein Webhook (`webhook=True`) - er kommt von einem anderen Server, ohne
Keks, und weist sich selbst aus (Schluessel in der Adresse, Signatur).
Die Oberflaeche erkennt daran, dass nicht die Seite kaputt ist, sondern das
Modul aus (`core/frontend/api/http.ts`). MCP filtert selbst
(`core/extensions/mcp/backend/server.py`), weil dort alles ueber einen Pfad laeuft.
"""

from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware, get_token

from core.backend.registry import ROUTERS, TABLE_OWNERS, RegisteredRouter
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled

HEADER = "X-Modulstack-Module-Disabled"

DB_PREFIX = "/api/db/"
#: Wege des Core, deren naechster Teil eine Tabelle bzw. einen Import eines Moduls nennt.
EXPORT_PREFIX = "/api/export/"
IMPORT_PREFIX = "/api/imports/"

SAFE_METHODS = ("GET", "HEAD", "OPTIONS", "TRACE")


def router_for_path(path: str) -> RegisteredRouter | None:
    """Der angemeldete Router, dem diese Adresse gehoert."""
    # Der laengste passende Praefix gewinnt: eine Erweiterung haengt ihren Router
    # unter den ihres Moduls (`/dashboard/zitat` unter `/dashboard`) und muss
    # trotzdem fuer sich abschaltbar sein. Ebenso liegt ein oeffentlicher Router
    # unter dem geschlossenen seines Moduls (`/libreworkspace/setup`).
    best = None
    for entry in ROUTERS:
        base = f"/api{entry.prefix}"
        if (path == base or path.startswith(base + "/")) and (best is None or len(entry.prefix) > len(best.prefix)):
            best = entry
    return best


def module_for_path(path: str) -> str | None:
    """Welchem Modul diese Adresse gehoert - oder `None` fuer den Core."""
    for prefix in (DB_PREFIX, EXPORT_PREFIX):
        if path.startswith(prefix):
            table = path[len(prefix):].split("/", 1)[0]
            owner = TABLE_OWNERS.get(table)
            return None if owner in (None, "core") else owner
    if path.startswith(IMPORT_PREFIX):
        from core.backend.registry import IMPORTS

        target = IMPORTS.get(path[len(IMPORT_PREFIX):].split("/", 1)[0])
        return None if target is None or target.module == "core" else target.module
    best = router_for_path(path)
    if best is None:
        return None
    return None if best.module == "core" else best.module


def module_usable(user, module: str | None) -> bool:
    """Ist das Modul (oder die Erweiterung) an und fuer die Gruppen dieses Kontos frei? Core immer."""
    if not module or module == "core":
        return True
    return is_enabled(module) and is_allowed(user, module) and is_allowed(user, module.split(".", 1)[0])


def is_public_path(path: str) -> bool:
    """Gehoert die Adresse einem Router, der ohne Anmeldung erreichbar ist?"""
    if path.startswith((DB_PREFIX, EXPORT_PREFIX, IMPORT_PREFIX)):
        return False
    entry = router_for_path(path)
    return entry is not None and entry.public


def is_webhook_path(path: str) -> bool:
    """Gehoert die Adresse einem Webhook - oeffentlich und ohne CSRF?"""
    if path.startswith((DB_PREFIX, EXPORT_PREFIX, IMPORT_PREFIX)):
        return False
    entry = router_for_path(path)
    return entry is not None and entry.public and entry.webhook


def is_everyone_path(path: str) -> bool:
    """Gehoert die Adresse einem Router fuer jedes Konto, gleich welche Freigabe?"""
    if path.startswith((DB_PREFIX, EXPORT_PREFIX, IMPORT_PREFIX)):
        return False
    entry = router_for_path(path)
    return entry is not None and entry.everyone


def _anonymous_without_key(request) -> bool:
    """Weder Sitzung noch Schluessel - die Anmeldepruefung von django-ninja antwortet dann 401.
    Mit Schluessel ist der Nutzer hier noch anonym (ninja prueft ihn erst spaeter), darum bleibt
    eine solche Anfrage an der Tuer haengen, wenn das Modul nicht fuer alle ist."""
    return not getattr(request.user, "is_authenticated", False) and not request.META.get("HTTP_AUTHORIZATION")


def _csrf_rejected(request):
    """Djangos eigene Pruefung - dieselbe wie fuer jede Sitzung, nur hier ausgeloest."""
    return CsrfViewMiddleware(lambda r: None).process_view(request, lambda r: None, (), {})


def _label(module: str) -> str:
    """Der Name fuer Menschen - „Projekte im Portal“ statt `kundenportal.projekte`."""
    from django.conf import settings

    product = settings.PRODUCT
    spec = product.extension(module) if "." in module else product.spec(module)
    return (getattr(spec, "label", "") or module) if spec is not None else module


def disabled_response(module: str) -> JsonResponse:
    what = "Die Erweiterung" if "." in module else "Das Modul"
    response = JsonResponse(
        {"detail": f"{what} „{_label(module)}“ ist abgeschaltet.", "module": module}, status=404
    )
    response[HEADER] = module
    return response


def forbidden_response(module: str) -> JsonResponse:
    return JsonResponse(
        {"detail": "Diese App ist für deine Gruppen nicht freigegeben.", "module": module}, status=403
    )


class ModuleGateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            module = module_for_path(request.path)
            if module and not is_enabled(module):
                return disabled_response(module)
            if is_public_path(request.path):
                if request.method in SAFE_METHODS:
                    get_token(request)
                elif is_webhook_path(request.path):
                    pass
                elif _csrf_rejected(request) is not None:
                    return JsonResponse(
                        {"detail": "Die Anfrage kam ohne gültiges CSRF-Zeichen."}, status=403
                    )
            elif module and _anonymous_without_key(request):
                # Ohne Anmeldung und ohne Schluessel: django-ninja antwortet 401, und die Seite
                # leitet zur Anmeldung - ein 403 hier hiesse „nicht freigegeben“.
                pass
            elif module and not is_allowed(request.user, module) and not is_everyone_path(request.path):
                return forbidden_response(module)
        return self.get_response(request)
