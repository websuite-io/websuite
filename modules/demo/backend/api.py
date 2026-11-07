"""
`/api/demo` - die Demo-Instanz.

- `GET /demo/info` - ist das eine Demo, wird nachts zurueckgesetzt? Fuer den Hinweis in der Kopfzeile,
  jedes angemeldete Konto (`everyone`). Ohne Daten.
- `GET /demo/login` - die Demo-Zugaenge (Team und Portal, nie der Admin) fuer die Anmeldeseite, ohne Anmeldung (`public`) - nur auf
  einer Demo-Instanz **und** wenn der Admin den Schalter „auf der Anmeldeseite zeigen“ an hat; sonst leer.
- `GET /demo/state`, `PUT /demo/settings`, `POST /demo/generate|reset|passwords` - nur
  Administratoren, nur mit Sitzung (`session_only`), Aendern nur frisch angemeldet. Ohne
  `MODULSTACK_DEMO=1` antwortet jede Aktion mit 403, und der Zustand nennt nur „keine Demo-Instanz“.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from core.backend.platform import demo as core_demo

from . import service
from .models import DemoState

router = Router(auth=django_auth)
info_router = Router(auth=django_auth)
login_router = Router(auth=None)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Demo richtet nur ein Administrator ein."))


def require_demo_instance() -> None:
    if not core_demo.is_demo_instance():
        raise HttpError(403, tr("Das ist keine Demo-Instanz - hier wird nichts angelegt oder gelöscht."))


def accounts_out(state: DemoState, *, admin: bool = True) -> list[dict]:
    """Die Zugaenge der Demo. Die Anmeldeseite zeigt nie den Demo-Admin (`admin=False`)."""
    words = service.passwords(state)
    out = [{"role": "admin", "username": service.ADMIN, "password": words["admin"]}] if admin else []
    out += [{"role": "team", "username": service.TEAM, "password": words["team"]}]
    portal = next((r for r in state.last_run or [] if r.get("module") == "kundenportal" and r.get("ok")), None)
    if portal is not None:
        out += [{"role": "portal", "username": name, "password": words["portal"]} for name in service.PORTAL]
    return out


def state_out(state: DemoState) -> dict:
    if not core_demo.is_demo_instance():
        return {"demo": False}
    return {
        "demo": True, "nightly": state.nightly, "reset_hour": state.reset_hour, "login_hint": state.login_hint,
        "password_from_env": bool(service.env_password()),
        "generated_at": state.generated_at.isoformat() if state.generated_at else None,
        "last_run": core_demo.translated(state.last_run or []), "providers": core_demo.registered(),
        "accounts": accounts_out(state) if state.generated_at else [],
    }


@info_router.get("")
def info(request):
    if not core_demo.is_demo_instance():
        return {"demo": False}
    state = DemoState.load()
    return {"demo": True, "nightly": state.nightly, "reset_hour": state.reset_hour}


@login_router.get("")
def login_hint(request):
    """
    Nur Namen und Passwoerter der Demo-Konten - und nur, wenn beides gilt: Demo-Instanz und Schalter an.
    Nie der Demo-Admin: er sieht die Einstellungen der Module und darf dort schreiben - den gibt der
    Betreiber nur bewusst weiter (Einstellungen → Demo).
    """
    if not core_demo.is_demo_instance():
        return {"accounts": []}
    state = DemoState.load()
    if not state.login_hint or state.generated_at is None:
        return {"accounts": []}
    return {"accounts": accounts_out(state, admin=False)}


@router.get("/state")
def get_state(request):
    require_admin(request)
    return state_out(DemoState.load())


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    require_demo_instance()
    require_recent_login(request)
    state = DemoState.load()
    for key in ("nightly", "login_hint"):
        if key in body:
            if not isinstance(body[key], bool):
                raise HttpError(400, tr("{key} ist ja oder nein.", key=key))
            setattr(state, key, body[key])
    if "reset_hour" in body:
        hour = body["reset_hour"]
        if isinstance(hour, bool) or not isinstance(hour, int) or not 0 <= hour <= 23:
            raise HttpError(400, tr("Die Stunde liegt zwischen 0 und 23."))
        state.reset_hour = hour
    state.save()
    return state_out(state)


@router.post("/generate")
def generate(request):
    require_admin(request)
    require_demo_instance()
    require_recent_login(request)
    if DemoState.load().generated_at is not None:
        raise HttpError(409, tr("Die Demo-Daten gibt es schon - zum Neuanlegen „Alles zurücksetzen“."))
    service.remember_modules()
    service.generate(reset=False)
    return state_out(DemoState.load())


@router.post("/reset")
def reset(request):
    require_admin(request)
    require_demo_instance()
    require_recent_login(request)
    service.remember_modules()
    service.generate(reset=True)
    return state_out(DemoState.load())


@router.post("/passwords")
def new_passwords(request):
    require_admin(request)
    require_demo_instance()
    require_recent_login(request)
    if service.env_password():
        raise HttpError(409, tr("Das Passwort kommt aus MODULSTACK_DEMO_PASSWORD."))
    state = DemoState.load()
    service.renew_passwords(state)
    if state.generated_at is not None:
        service.generate(reset=True)
    return state_out(DemoState.load())
