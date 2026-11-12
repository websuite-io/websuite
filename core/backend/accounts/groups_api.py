"""
Gruppen und wer darin ist - Einstellungen → Gruppen, nur fuer Administratoren.

Die Gruppen sind die von Django. Konten, die sich ueber Libre Workspace (OIDC)
anmelden, bekommen ihre Gruppen bei jeder Anmeldung von dort
(`core/extensions/oidc/backend/oidc.py`); sie lassen sich hier nicht aendern, sonst waere die
Aenderung bei der naechsten Anmeldung wieder weg. Lokale Konten ordnet man hier
zu. Wofuer eine Gruppe gut ist, steht an den Modulen (`registry/access.py`).
"""

import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.platform.models import ApiKey, OidcIdentity, ServiceAccount
from core.backend.registry import RIGHTS
from core.backend.registry.access import AccessError, read_access, write_access
from core.backend.registry.rights import read_rights, with_entry, without_group, write_rights
from core.backend.i18n import tr

groups_router = Router(auth=django_auth, tags=["groups"])

NAME = re.compile(r"^[\w.\- ]{1,80}$")


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Gruppen verwalten darf nur ein Administrator."))


def _overview() -> dict:
    oidc_ids = set(OidcIdentity.objects.values_list("user_id", flat=True))
    services = dict(ServiceAccount.objects.values_list("user_id", "label"))
    stored = read_rights(settings.DATA_DIR)
    users = get_user_model().objects.order_by("username").prefetch_related("groups")
    groups = Group.objects.order_by("name").prefetch_related("user_set")
    return {
        "groups": [{"name": g.name, "members": g.user_set.count(), "rights": list(stored["groups"].get(g.name, ()))}
                   for g in groups],
        # Die Rechte, die die Module angemeldet haben (`register_right`) - Beschriftung in deren Texten.
        "rights": [{"name": r.name, "module": r.module} for r in RIGHTS.values()],
        "accounts": [
            {
                "id": str(u.pk),
                "username": u.get_username(),
                "email": u.email,
                "is_staff": bool(u.is_staff),
                "groups": sorted(g.name for g in u.groups.all()),
                # Gruppen kommen aus Libre Workspace - hier nur zum Ansehen.
                "oidc": u.pk in oidc_ids,
                # Rechte direkt am Konto - auch bei Konten aus Libre Workspace.
                "rights": list(stored["users"].get(u.get_username(), ())),
                # Ein Dienstkonto (Core 1.3.8): ohne Menschen, nur mit API-Schluessel - `label` sagt, wofuer.
                "service": services.get(u.pk),
            }
            for u in users
            if u.is_active
        ],
    }


@groups_router.get("")
def overview(request):
    _require_admin(request)
    return _overview()


# --- Dienstkonten (Core 1.3.8) -------------------------------------------------------------------
#
# Konten ohne Menschen, nur mit API-Schluessel (`ServiceAccount`). Anlegen, Schluessel ausstellen und
# abschalten nur ein Administrator, frisch angemeldet und nur in der Sitzung (`/api/groups` steht in
# `SESSION_ONLY`) - ein Schluessel stellt nie einen Schluessel aus. Rechte bekommen sie wie jedes Konto
# (`/accounts/{id}/rights`, Gruppen).

SERVICE_LABEL = re.compile(r"^[\w.\- ]{1,60}$")


def _service(user_id: str) -> ServiceAccount:
    account = ServiceAccount.objects.select_related("user").filter(user_id=user_id if str(user_id).isdigit() else -1,
                                                                    user__is_active=True).first()
    if account is None:
        raise HttpError(404, tr("Dieses Dienstkonto gibt es nicht."))
    return account


@groups_router.post("/service-accounts")
def create_service_account(request, body: dict = Body(...)):
    _require_admin(request)
    require_recent_login(request)
    label = str(body.get("label") or "").strip()
    if not SERVICE_LABEL.match(label):
        raise HttpError(400, tr("Bitte einen Namen angeben, z. B. „n8n“."))
    from core.backend.accounts import service_accounts

    service_accounts.create(label, created_by=request.user)
    return _overview()


@groups_router.delete("/service-accounts/{user_id}")
def remove_service_account(request, user_id: str):
    """Abschalten: das Konto ist aus, alle seine Schluessel sind widerrufen. Was es angelegt hat, bleibt."""
    from django.utils import timezone

    _require_admin(request)
    require_recent_login(request)
    account = _service(user_id)
    with transaction.atomic():
        ApiKey.objects.filter(user=account.user, revoked_at__isnull=True).update(revoked_at=timezone.now())
        type(account.user).objects.filter(pk=account.user_id).update(is_active=False)
    return _overview()


@groups_router.get("/service-accounts/{user_id}/keys")
def service_keys(request, user_id: str):
    from core.backend.platform.access import describe

    _require_admin(request)
    account = _service(user_id)
    keys = ApiKey.objects.filter(user=account.user, kind=ApiKey.KEY, revoked_at__isnull=True).order_by("-created_at")
    return [describe(k) for k in keys]


@groups_router.post("/service-accounts/{user_id}/keys")
def create_service_key(request, user_id: str, body: dict = Body(...)):
    """Einen Schluessel fuer das Dienstkonto - das Geheimnis steht nur in dieser Antwort."""
    from core.backend.platform.access import describe, digest, new_secret
    from core.backend.platform.exports import log_export

    _require_admin(request)
    require_recent_login(request)
    account = _service(user_id)
    name = str(body.get("name") or "").strip()[:100]
    scope = body.get("scope") or ApiKey.WRITE
    if not name:
        raise HttpError(400, tr("Bitte einen Namen angeben, z. B. „Claude Code“."))
    if scope not in dict(ApiKey.SCOPES):
        raise HttpError(400, tr("Unbekannte Berechtigung."))
    secret = new_secret()
    key = ApiKey.objects.create(user=account.user, name=name, scope=scope, kind=ApiKey.KEY,
                                prefix=secret[:10], key_hash=digest(secret))
    log_export(request.user, "api_key", scope=scope)
    return {**describe(key), "secret": secret}


@groups_router.delete("/service-accounts/{user_id}/keys/{key_id}")
def revoke_service_key(request, user_id: str, key_id: str):
    from django.core.exceptions import ValidationError
    from django.utils import timezone

    _require_admin(request)
    require_recent_login(request)
    account = _service(user_id)
    try:
        updated = ApiKey.objects.filter(pk=key_id, user=account.user, revoked_at__isnull=True).update(
            revoked_at=timezone.now())
    except (ValueError, ValidationError):
        updated = 0
    if not updated:
        raise HttpError(404, tr("Diesen Schlüssel gibt es nicht."))
    return {"revoked": True}
#
# Die Wege der Dienstkonten stehen vor `/{name}` der Gruppen - sonst faenge der sie ab.


@groups_router.post("")
def create_group(request, body: dict = Body(...)):
    _require_admin(request)
    name = str(body.get("name") or "").strip()
    if not NAME.match(name):
        raise HttpError(400, tr("Ein Name aus Buchstaben, Ziffern, Leerzeichen, Punkt, Bindestrich - höchstens 80 Zeichen."))
    if Group.objects.filter(name__iexact=name).exists():
        raise HttpError(409, tr("Die Gruppe „{name}“ gibt es schon.", name=name))
    Group.objects.create(name=name)
    return _overview()


@groups_router.delete("/{name}")
def delete_group(request, name: str):
    _require_admin(request)
    group = Group.objects.filter(name=name).first()
    if group is None:
        raise HttpError(404, tr("Die Gruppe „{name}“ gibt es nicht.", name=name))
    with transaction.atomic():
        group.delete()
    # Eine Freigabe fuer eine Gruppe, die es nicht mehr gibt, sperrte das Modul
    # still fuer alle - also faellt sie mit heraus.
    try:
        access = read_access(settings.DATA_DIR)
    except AccessError:
        access = {}
    cleaned = {m: tuple(g for g in gs if g != name) for m, gs in access.items()}
    if cleaned != access:
        write_access(settings.DATA_DIR, cleaned)
    # Ihre Rechte gehen mit - eine neue Gruppe gleichen Namens finge sonst mit ihnen an.
    write_rights(settings.DATA_DIR, without_group(read_rights(settings.DATA_DIR), name))
    return _overview()


def _names(body: dict) -> list[str]:
    names = body.get("rights")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise HttpError(400, tr("'rights' muss eine Liste von Rechten sein."))
    unknown = sorted(set(names) - set(RIGHTS))
    if unknown:
        raise HttpError(400, tr("Diese Rechte gibt es nicht: {unknown}", unknown=', '.join(unknown)))
    return names


@groups_router.put("/{name}/rights")
def set_group_rights(request, name: str, body: dict = Body(...)):
    """Die Rechte einer Gruppe - auch einer aus Libre Workspace, in der noch niemand angemeldet war."""
    _require_admin(request)
    names = _names(body)
    write_rights(settings.DATA_DIR, with_entry(read_rights(settings.DATA_DIR), "groups", name, names))
    return _overview()


@groups_router.put("/accounts/{user_id}/rights")
def set_account_rights(request, user_id: str, body: dict = Body(...)):
    _require_admin(request)
    user = get_user_model().objects.filter(pk=user_id).first()
    if user is None:
        raise HttpError(404, tr("Das Konto gibt es nicht."))
    names = _names(body)
    write_rights(settings.DATA_DIR, with_entry(read_rights(settings.DATA_DIR), "users", user.get_username(), names))
    return _overview()


@groups_router.put("/accounts/{user_id}")
def set_account_groups(request, user_id: str, body: dict = Body(...)):
    _require_admin(request)
    user = get_user_model().objects.filter(pk=user_id).first()
    if user is None:
        raise HttpError(404, tr("Das Konto gibt es nicht."))
    if OidcIdentity.objects.filter(user=user).exists():
        provider = settings.MODULSTACK_OIDC.get("NAME") or "dem Anmeldedienst"
        raise HttpError(409, tr("Die Gruppen dieses Kontos kommen aus {provider} und werden dort geändert.", provider=provider))
    names = body.get("groups")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise HttpError(400, tr("'groups' muss eine Liste von Gruppennamen sein."))
    groups = list(Group.objects.filter(name__in=names))
    missing = sorted(set(names) - {g.name for g in groups})
    if missing:
        raise HttpError(400, tr("Diese Gruppen gibt es nicht: {missing}", missing=', '.join(missing)))
    user.groups.set(groups)
    return _overview()


