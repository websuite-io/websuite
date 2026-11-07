"""
Was die KI zur Suche in der Kopfzeile beiträgt (KI 1.0, Core 1.3.8 `register_search`).

Die eigenen Unterhaltungen nach Titel - nur die des Kontos (`base_queryset` über `ki_conversations`, derselbe
Weg wie `/api/db`, mit dem `read_right` `ki.chat` der Tabelle; seit Core 1.3.8 prüft es `base_queryset` selbst,
die Abfrage des Rechts hier spart nur die Datenbank). Der Text
der Nachrichten wird nicht durchsucht. Angemeldet mit `session_only` wie der Router `/api/ki`: mit einem
API-Schlüssel findet die Suche hier nichts.
"""

from core.backend.database.db_api import base_queryset
from core.backend.registry import TABLES
from core.backend.registry.rights import has_right

RIGHT = "ki.chat"


def search(user, text: str, limit: int) -> list[dict]:
    text = (text or "").strip()[:100]
    if not text or not has_right(user, RIGHT):
        return []
    found = (base_queryset(TABLES["ki_conversations"], user).filter(title__icontains=text)
             .only("id", "title", "model", "updated_at").order_by("-updated_at")[:limit])
    return [{"title": c.title, "kind": "ki.search.conversation", "href": f"/ki/{c.pk}", "detail": c.model}
            for c in found]
