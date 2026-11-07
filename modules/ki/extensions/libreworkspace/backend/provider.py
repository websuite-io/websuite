"""
Der Anbieter `libreworkspace`: Adresse und Schluessel des KI-Gateways fuer das angemeldete Konto.

Kurz zwischengespeichert (`TTL`, je Konto) - **nur im Speicher dieses Prozesses**, nicht im Cache
von Django (der koennte einmal eine Datenbank sein), nie in der Datenbank, nie im Browser. Kein
Zugang wird kuerzer gemerkt (`TTL_NONE`), damit eine neue Stufe bald greift und der Knopf unten
rechts nicht bei jeder Seite Libre Workspace fragt. Antwortet Libre Workspace nicht, gilt fuer
eine Weile kein Zugang (dann fragt das Register den naechsten Anbieter) - geloggt, ohne Schluessel.
"""

import logging
import threading
import time

from modules.ki.public import Access
from modules.libreworkspace.public import AiUnavailable, ai_access

log = logging.getLogger(__name__)

NAME = "libreworkspace"
MODULE = "ki.libreworkspace"
TTL = 300
TTL_NONE = 60

_lock = threading.Lock()
#: `user.pk -> (bis, Access | None)`
_cache: dict = {}


def forget(user=None) -> None:
    """Den Zwischenspeicher leeren - fuer ein Konto oder ganz."""
    with _lock:
        if user is None:
            _cache.clear()
        else:
            _cache.pop(getattr(user, "pk", None), None)


def _fetch(user) -> Access | None:
    try:
        found = ai_access(user)
    except AiUnavailable as error:
        log.warning("KI: Libre Workspace nicht zu fragen: %s", error)
        return None
    if found is None:
        return None
    return Access(base_url=found.base_url, api_key=found.api_key, source=f"{NAME}:{user.pk}",
                  detail=found.tier, user=found.user)


def resolve(user) -> Access | None:
    if not getattr(user, "is_authenticated", False) or user.pk is None:
        return None
    now = time.monotonic()
    with _lock:
        hit = _cache.get(user.pk)
        if hit and hit[0] > now:
            return hit[1]
    access = _fetch(user)
    with _lock:
        _cache[user.pk] = (now + (TTL if access else TTL_NONE), access)
    return access
