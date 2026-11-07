"""
Verbindungen zu anderen Diensten - was Module am Server davon brauchen.

Die Verbindungen selbst stehen in `core.Connection`, gepflegt unter
Einstellungen → Verbindungen (`connections_api.py`). Ein Modul speichert nur die
`id` der Verbindung, die es nutzt, und holt sie sich hier - samt Geheimnis, das
den Server nie verlaesst.
"""

from urllib.parse import urlparse

from core.backend.registry import CONNECTION_KINDS
from core.backend.registry.state import is_enabled

from .models import Connection
from core.backend.i18n import tr


def get(connection_id, kind: str | None = None) -> Connection | None:
    """Die Verbindung - oder `None`, wenn es sie (dieser Art) nicht gibt."""
    if not connection_id:
        return None
    try:
        query = Connection.objects.filter(pk=connection_id)
    except Exception:
        return None
    if kind:
        query = query.filter(kind=kind)
    try:
        return query.first()
    except Exception:  # keine gueltige UUID
        return None


def available_kinds():
    """Die Arten, deren Modul gerade an ist."""
    shown = (k.shown(is_enabled) for k in CONNECTION_KINDS.values())
    return [k for k in shown if k is not None]


def check_url(url: str) -> str:
    """
    Nur `https://` - das Geheimnis geht im Kopf mit. Ausnahme: dieser Rechner
    (`localhost`), wo es zum Entwickeln ohne Zertifikat gehen muss.
    """
    url = (url or "").strip().rstrip("/")
    parsed = urlparse(url)
    if parsed.scheme == "https" and parsed.netloc:
        return url
    if parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1"):
        return url
    raise ValueError(tr("Die Adresse muss mit https:// beginnen."))
