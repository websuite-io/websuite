"""
`POST /api/api-keys` - einen Schluessel anlegen (Erweiterung `core.api_keys`).

Das Geheimnis steht nur in dieser Antwort, gespeichert wird sein Hash. Nur mit Sitzung, frischer
Anmeldung und dem Recht „Daten exportieren“ (`core.export`) - mit einem Schluessel liest ein Programm
alles, was das Konto sieht. Liste und Widerrufen sind `/api/keys` im Core.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.platform.access import describe, digest, new_secret
from core.backend.platform.exports import log_export, require_export
from core.backend.platform.models import ApiKey
from core.backend.i18n import tr

router = Router(auth=django_auth)


@router.post("")
def create_key(request, body: dict = Body(...)):
    """Einen Schluessel anlegen. Das Geheimnis steht nur in dieser Antwort. Nur mit frischer Anmeldung."""
    require_export(request)
    require_recent_login(request)
    name = (body.get("name") or "").strip()[:100]
    scope = body.get("scope") or ApiKey.WRITE
    if not name:
        raise HttpError(400, tr("Bitte einen Namen angeben, z. B. „Claude Code“."))
    if scope not in dict(ApiKey.SCOPES):
        raise HttpError(400, tr("Unbekannte Berechtigung."))
    secret = new_secret()
    key = ApiKey.objects.create(
        user=request.user, name=name, scope=scope, kind=ApiKey.KEY,
        prefix=secret[:10], key_hash=digest(secret),
    )
    log_export(request.user, "api_key", scope=scope)
    return {**describe(key), "secret": secret}
