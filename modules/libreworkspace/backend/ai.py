"""
Der Zugang eines Kontos zum KI-Gateway von Libre Workspace - ueber die Erweiterung auf dem Server.

Die Erweiterung (`server/websuite/api/views_ai.py`, `GET /api/v2/ai/credentials/?sub=…`) fragt dort
`services.ai_service.get_user_ai_credentials` und gibt Adresse, Schluessel und Stufe heraus - fuer
den Benutzer, den modulstack.app ueber OIDC kennt. Gefragt wird mit dem `sub` dieser Anmeldung
(`OidcIdentity` beim eingestellten Anbieter, `MODULSTACK_OIDC_ISSUER`), nie mit dem Namen: der
laesst sich hier und dort anders vergeben. Ein Konto ohne Anmeldung ueber Libre Workspace bekommt
nichts.

Angemeldet wird wie bei jedem Aufruf der Erweiterung mit ihrem Schluessel (`client.forward`).
Der Schluessel des Gateways bleibt im Speicher des Servers; gespeichert wird hier nichts.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from urllib.parse import urlencode

from django.conf import settings

from . import client

log = logging.getLogger(__name__)

#: Mehr braucht die Frage nicht - der Chat soll nicht lange auf Libre Workspace warten.
TIMEOUT = 10


class AiUnavailable(Exception):
    """Libre Workspace war nicht zu fragen - nicht dasselbe wie „kein Zugang“."""


@dataclass(frozen=True)
class AiAccess:
    #: OpenAI-kompatibel, bis `/v1`.
    base_url: str
    api_key: str = field(default="", repr=False)
    tier: str = ""
    #: Der Benutzername bei Libre Workspace.
    user: str = ""


def ai_subject(user) -> str:
    """Die Kennung des Kontos beim Anmeldedienst (OIDC `sub`) - leer ohne Anmeldung ueber ihn."""
    from core.backend.platform.models import OidcIdentity

    issuer = str((getattr(settings, "MODULSTACK_OIDC", {}) or {}).get("ISSUER") or "").rstrip("/")
    if not issuer or not getattr(user, "is_authenticated", False):
        return ""
    found = OidcIdentity.objects.filter(user=user, issuer=issuer).values_list("subject", flat=True).first()
    return str(found or "")


def ai_access(user) -> AiAccess | None:
    """
    Adresse, Schluessel und Stufe fuer dieses Konto - `None`, wenn es keinen Zugang hat (Stufe
    `none`, Gateway aus, keine Anmeldung ueber Libre Workspace, keine Verbindung eingerichtet).
    Wirft `AiUnavailable`, wenn Libre Workspace nicht antwortet.
    """
    if not client.configured():
        return None
    subject = ai_subject(user)
    if not subject:
        return None
    try:
        response = client.forward("GET", "ai/credentials/", query=urlencode({"sub": subject}), timeout=TIMEOUT)
    except client.ExtensionError as error:
        raise AiUnavailable(str(error)) from error
    if response.status_code == 404:
        return None
    if response.status_code != 200:
        log.warning("Libre Workspace: KI-Zugang antwortet %s", response.status_code)
        raise AiUnavailable(f"HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError as error:
        raise AiUnavailable("keine lesbare Antwort") from error
    base_url = str(data.get("base_url") or "").strip().rstrip("/") if isinstance(data, dict) else ""
    if not base_url.startswith(("https://", "http://")):
        return None
    return AiAccess(base_url=base_url, api_key=str(data.get("api_key") or ""), tier=str(data.get("tier") or ""),
                    user=str(data.get("user") or ""))
