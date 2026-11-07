"""
Suche ueber alle Module (Core 1.3.8) - `GET /api/search?q=…`, die Suche im App-Menue der Kopfzeile.

Jedes Modul meldet mit `register_search(module, search)` an, was es findet; der Core fragt jeden
Anbieter eines eingeschalteten Moduls (und einer eingeschalteten Erweiterung), das das Konto sehen darf
(`module_gate.module_usable`, dieselbe Tuer wie vor `/api/db`), und gibt die Treffer nach Modul zurueck.
Ein Treffer kann eine Nummer tragen (`number`, wie gespeichert: `O3305PR1T1`) - die Oberflaeche zeigt sie mit
Strichen (`RecordNumber`); sucht ein Anbieter mit `database/numbers.number_condition`, findet er auch diese Form.
Was ein Anbieter liefert, darf nur aus dem stammen, was das Konto ohnehin lesen darf: Zeilen ueber
`db_api.base_queryset` (Eigentum, Teilen, Unternehmen, `Table.access` und `Table.read_right` - wie
`/api/db`), keine Werte aus Spalten, die `hidden_columns` ausblendet. Der Core prueft danach nur die
Form: Titel, Art, ein Pfad der App.

Bei PostgreSQL und SQLite gleich (`icontains`); ein Volltextindex kann spaeter je Modul dazukommen.
"""

import logging

from ninja import Router
from ninja.errors import HttpError

from core.backend.i18n import tr
from core.backend.platform.app_paths import is_app_path

router = Router()
logger = logging.getLogger(__name__)

#: Treffer je Modul.
PER_MODULE = 8
MIN_LENGTH, MAX_LENGTH = 2, 100


def _app_path(href) -> str | None:
    href = str(href or "")
    if not is_app_path(href, 10_000):
        return None
    return href[:300]


@router.get("")
def search(request, q: str = ""):
    from core.backend.platform.access import via_session
    from core.backend.platform.module_gate import module_usable
    from core.backend.registry import SEARCH_PROVIDERS

    text = (q or "").strip()
    if len(text) < MIN_LENGTH or len(text) > MAX_LENGTH:
        raise HttpError(400, tr("Zwischen {min} und {max} Zeichen.", min=MIN_LENGTH, max=MAX_LENGTH))
    groups = []
    for provider in list(SEARCH_PROVIDERS.values()):
        # Dieselbe Tuer wie vor `/api/db` und den Routern: Modul *und* Erweiterung an und fuer das Konto frei.
        if not module_usable(request.user, provider.module):
            continue
        # Ein Modul, das nur aus der Sitzung erreichbar ist (`session_only`), findet auch hier nichts per Schluessel.
        if getattr(provider, "session_only", False) and not via_session(request):
            continue
        try:
            found = list(provider.search(request.user, text, PER_MODULE) or [])[:PER_MODULE]
        except Exception:  # noqa: BLE001 - ein Modul soll die Suche der anderen nicht mitnehmen
            logger.exception("Suche von %s gescheitert", provider.module)
            continue
        hits = []
        for hit in found:
            href = _app_path(hit.get("href")) if isinstance(hit, dict) else None
            if href is None or not hit.get("title"):
                continue
            entry = {"title": str(hit["title"])[:200], "kind": str(hit.get("kind") or "")[:120],
                     "detail": str(hit.get("detail") or "")[:200], "href": href}
            if hit.get("number"):
                entry["number"] = str(hit["number"])[:40]
            hits.append(entry)
        if hits:
            groups.append({"module": provider.module, "hits": hits})
    return {"groups": groups}
