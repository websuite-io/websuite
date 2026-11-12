"""
Zugang fuer Programme: Schluessel, Bearer-Anmeldung und ihre Verwaltung.

Bis hierher kannte die API nur die Sitzung im Browser - Claude Code, ein
Skript oder claude.ai kamen nicht hinein. Jetzt nimmt sie zusaetzlich
`Authorization: Bearer <geheimnis>` an, mit zwei Grenzen:

- **Nur lesen** heisst wirklich nur lesen: ein solcher Zugang darf nur GET.
- **Nicht ans Konto:** Anmeldung, Passwort, Sicherung, Einstellungen und die
  Schluessel selbst bleiben der Sitzung vorbehalten. Wer einen Schluessel
  erbeutet, soll damit weder das Passwort aendern noch sich weitere Schluessel
  ausstellen koennen.

Ein OAuth-Token (von claude.ai) gilt nur fuer die Adresse, fuer die es
ausgestellt wurde - den MCP-Endpunkt -, nicht fuer die ganze API (RFC 8707).

Seit Core 1.3.2 bringen Erweiterungen die Arten: Schluessel `core.api_keys` (Anlegen unter
`/api/api-keys`), OAuth-Tokens `core.mcp`. Hier bleibt, was immer gelten muss: die Tabelle, das
Pruefen eines Geheimnisses (`find_key` laesst nur Arten angeschalteter Erweiterungen herein), die
Liste der eigenen Zugaenge und das Widerrufen.
"""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError
from ninja.security import HttpBearer, django_auth

from core.backend.i18n import tr, use_account_language
from core.backend.platform.models import ApiKey

#: Woran man ein Geheimnis von modulstack.app erkennt - auch in einem Log.
PREFIX = "ms_"

#: Pfade des Core unter `/api`, die kein Schluessel erreicht.
#: Verbindungen, Gruppen und Rechte: mit einem erbeuteten Schluessel eines Administrators kaeme man
#: sonst an Zugangsdaten anderer Dienste. Webhooks auch: ein Abonnement leitet alle Ereignisse
#: dauerhaft ab, ueber den Widerruf des Schluessels hinaus (Sicherheits-Review 21.10.2026).
#: Module melden ihre selbst an: `register_router(…, session_only=True)` - etwa die Verwaltung des
#: Servers (Libre Workspace, als root). Alle zusammen: `session_only_paths()`.
SESSION_ONLY = ("/api/auth/", "/api/account/", "/api/settings", "/api/keys", "/api/modules", "/api/license", "/api/edition",
                "/api/connections", "/api/mcp-connections", "/api/groups", "/api/webhooks", "/api/updates", "/api/custom-fields",
                "/api/custom-tables", "/api/views", "/api/shares", "/api/notifications", "/api/i18n", "/api/companies/active", "/api/companies/admin",
                # Papierkorb (Core 1.3.8): wiederherstellen und endgueltig loeschen nur in der Oberflaeche.
                "/api/trash",
                # Aufbewahrungsfristen (Core 1.3.8): eine kuerzere Frist loescht Daten.
                "/api/retention",
                # Link-Pruefung (Core 1.3.8): ruft fremde Adressen ab - nur aus der Oberflaeche.
                "/api/apps/links/check")


def session_only_paths() -> tuple[str, ...]:
    """Was kein Schluessel erreicht: die Pfade des Core und die Router mit `session_only`."""
    from core.backend.registry import ROUTERS

    return SESSION_ONLY + tuple(f"/api{entry.prefix}" for entry in ROUTERS if entry.session_only)

READ_METHODS = ("GET", "HEAD", "OPTIONS")


def via_session(request) -> bool:
    """
    Kam die Anfrage ueber die Sitzung im Browser - nicht ueber einen Schluessel (`ApiKeyAuth` setzt
    `request.api_key`)? Fuer Wege, die nur ein Mensch in der Oberflaeche ausloesen soll (etwa eine
    Mail nach aussen); MCP und Aufgaben haben keine Anfrage und zaehlen nie als Sitzung.
    """
    return request is not None and getattr(request, "api_key", None) is None and hasattr(request, "session")


def new_secret() -> str:
    return PREFIX + secrets.token_urlsafe(32)


def digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def public_url(request=None) -> str:
    """
    Unter welcher Adresse dieser Server von aussen erreichbar ist.

    `MODULSTACK_PUBLIC_URL` gewinnt - hinter einem Tunnel oder Proxy kennt der
    Server seine oeffentliche Adresse sonst nicht. Ohne sie die der Anfrage.
    """
    configured = getattr(settings, "MODULSTACK_PUBLIC_URL", "")
    if configured:
        return configured.rstrip("/")
    if request is not None:
        return request.build_absolute_uri("/").rstrip("/")
    return "http://localhost:8000"


def bearer_secret(request) -> str | None:
    header = request.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    secret = header[7:].strip()
    return secret or None


def kind_accepted(kind: str) -> bool:
    """
    Gilt diese Art von Zugang gerade? Nur, wenn eine Erweiterung sie angemeldet hat und an ist
    (`register_access_kind`: `key` von `core.api_keys`, `oauth` von `core.mcp`).
    """
    from core.backend.registry import ACCESS_KINDS
    from core.backend.registry.state import is_enabled

    module = ACCESS_KINDS.get(kind)
    return module is not None and is_enabled(module)


def find_key(secret: str) -> ApiKey | None:
    """Der gueltige Zugang zu diesem Geheimnis - oder None."""
    key = (
        ApiKey.objects.select_related("user")
        .filter(key_hash=digest(secret), revoked_at__isnull=True)
        .first()
    )
    if key is None or not key.user.is_active:
        return None
    # Ist die Erweiterung aus, die diese Art anbietet, gilt keiner ihrer Zugaenge.
    if not kind_accepted(key.kind):
        return None
    # Ein Portal-Konto (Kunde) kommt nur über die Sitzung herein - siehe `portal_gate.py`.
    from .portal import is_portal

    if is_portal(key.user):
        return None
    # Auf einer Demo-Instanz gilt kein Schluessel eines Demo-Kontos (`platform/demo.py`).
    from .demo import demo_locked

    if demo_locked(key.user):
        return None
    # Ohne das Recht „Daten exportieren“ ruhen Schluessel und MCP-Zugaenge des Kontos - wer das
    # Recht verliert, liest auch per Programm nichts mehr. Bekommt er es wieder, gelten sie wieder.
    from .exports import can_export

    if not can_export(key.user):
        return None
    if key.expires_at and key.expires_at <= timezone.now():
        return None
    return key


def touch(key: ApiKey) -> None:
    """Zuletzt benutzt - hoechstens einmal pro Minute geschrieben."""
    now = timezone.now()
    if key.last_used_at is None or now - key.last_used_at > timedelta(minutes=1):
        ApiKey.objects.filter(pk=key.pk).update(last_used_at=now)


class ApiKeyAuth(HttpBearer):
    """Bearer-Anmeldung fuer `/api` - neben, nicht statt der Sitzung."""

    def authenticate(self, request, token):
        if request.path.startswith(session_only_paths()):
            return None
        key = find_key(token)
        if key is None:
            return None
        # Ein OAuth-Token gehoert dem MCP-Endpunkt, nicht der ganzen API.
        if key.kind == ApiKey.OAUTH:
            return None
        if key.scope == ApiKey.READ and request.method not in READ_METHODS:
            raise HttpError(403, tr("Dieser Schlüssel darf nur lesen."))
        # `X-Company` (Core 1.3.5): nur ein Unternehmen des Kontos - ein fremdes endet mit 403.
        from core.backend.database.companies import check_header

        check_header(key.user)
        touch(key)
        request.user = key.user
        request.api_key = key
        # Ohne Seite davor gilt die Sprache des Kontos, nicht die des Programms.
        use_account_language(key.user, request)
        return key.user


# --- Verwaltung in den Einstellungen ----------------------------------------

router = Router(auth=django_auth)


def describe(key: ApiKey) -> dict:
    return {
        "id": str(key.id),
        "name": key.name,
        "kind": key.kind,
        "scope": key.scope,
        "prefix": key.prefix,
        "client": key.client.name if key.client_id else None,
        "created_at": key.created_at.isoformat(),
        "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
        "expires_at": key.expires_at.isoformat() if key.expires_at else None,
    }


@router.get("")
def list_keys(request):
    """
    Eigene, nicht widerrufene Zugaenge - Schluessel und verbundene Dienste. Anlegen bringt die
    Erweiterung `core.api_keys` (`/api/api-keys`); sehen und widerrufen geht immer, auch wenn sie aus ist.
    """
    keys = (
        ApiKey.objects.select_related("client")
        .filter(user=request.user, revoked_at__isnull=True)
        .order_by("-created_at")
    )
    now = timezone.now()
    visible = [
        k for k in keys
        # Ein abgelaufenes OAuth-Token bleibt sichtbar, solange es erneuert werden kann.
        if not k.expires_at or k.expires_at > now or (k.refresh_expires_at and k.refresh_expires_at > now)
    ]
    base = public_url(request)
    # Ohne das Recht „Daten exportieren“ ruhen die Zugaenge (`find_key`) - die Liste zeigt es.
    from .exports import can_export

    paused = not can_export(request.user)
    return {
        "keys": [{**describe(k), "paused": paused} for k in visible],
        "api_url": f"{base}/api",
        "mcp_url": f"{base}/mcp",
        "public_url_configured": bool(getattr(settings, "MODULSTACK_PUBLIC_URL", "")),
    }


@router.delete("/{key_id}")
def revoke_key(request, key_id: str):
    """Widerrufen statt loeschen - der Eintrag bleibt fuer die Nachvollziehbarkeit."""
    updated = ApiKey.objects.filter(
        pk=key_id, user=request.user, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    if not updated:
        raise HttpError(404, tr("Diesen Zugang gibt es nicht."))
    return {"ok": True}
