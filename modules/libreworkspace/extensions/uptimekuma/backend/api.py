"""
Die Verbindung zu Uptime Kuma - `/api/libreworkspace/uptimekuma`, nur Administratoren, nur mit Sitzung.

| Endpunkt | wer |
|---|---|
| `GET ""` - Adresse, ob ein Schluessel da ist, Zuordnung Monitor -> App | Administratoren |
| `PUT ""` - speichern | Administratoren, frisch angemeldet (ein Schluessel) |
| `POST /test` - mit dem Gespeicherten fragen, Zahl der Monitore | Administratoren |
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

from . import kuma

router = Router(auth=django_auth)


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


def _public(current: dict) -> dict:
    return {"url": current["url"], "has_key": bool(current["key"]), "apps": current["apps"]}


@router.get("")
def settings_view(request):
    _staff(request)
    return _public(kuma.read_settings())


@router.put("")
def save(request, body: dict = Body(...)):
    """Ein leerer Schluessel behaelt den bisherigen - aber nie fuer eine neue Adresse."""
    _staff(request)
    require_recent_login(request)
    current = kuma.read_settings()
    try:
        url = kuma.check_url(str(body.get("url") or ""))
    except kuma.KumaError as exc:
        raise HttpError(400, str(exc)) from exc
    key = str(body.get("key") or "").strip()
    if not key and url == current["url"]:
        key = current["key"]
    apps = body.get("apps") if isinstance(body.get("apps"), dict) else current["apps"]
    clean = {str(k)[:200]: str(v) for k, v in apps.items() if isinstance(v, str) and kuma.APP_ID.match(v)}
    return _public(kuma.write_settings({"url": url, "key": key, "apps": clean}))


@router.post("/test")
def test(request):
    _staff(request)
    current = kuma.read_settings()
    if not (current["url"] and current["key"]):
        return {"ok": False, "detail": tr("Adresse und API-Schlüssel fehlen."), "monitors": []}
    try:
        rows = kuma.fetch(current["url"], current["key"])
    except kuma.KumaError as exc:
        return {"ok": False, "detail": str(exc), "monitors": []}
    return {"ok": True, "detail": "", "monitors": sorted(rows)}
