"""
Messpunkte der Webseiten fuer den Leistungstest (Core 1.3.8, `register_load_check`). Ziel: 1 000 Seiten
(`demo.BULK_PER_SCALE` bei Faktor 1000) mit Verlauf - die Wege der Uebersicht und der Detailseite.
"""


def _checks(context):
    from .models import Website

    site = Website.objects.order_by("name").values_list("pk", flat=True).first()
    return f"/api/db/webseiten_checks?website_id=eq.{site}&order=created_at.desc&limit=200" if site else None


CHECKS = [
    {"name": "webseiten.list", "label": "Webseiten: Liste (50, mit Zahl)",
     "path": "/api/db/webseiten_sites?select=*&count=exact&order=name&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "webseiten.list.problems", "label": "Webseiten: Filter Status (nicht erreichbar)",
     "path": "/api/db/webseiten_sites?select=*&count=exact&status=eq.down&order=name&limit=50", "max_ms": 1000,
     "max_queries": 15},
    {"name": "webseiten.list.search", "label": "Webseiten: Suche in der Liste",
     "path": "/api/db/webseiten_sites?select=*&count=exact&q=kunde-00042&order=name&limit=50", "max_ms": 1000,
     "max_queries": 15},
    {"name": "webseiten.widget", "label": "Webseiten: alle Seiten (Widget)",
     "path": "/api/db/webseiten_sites?select=*&order=name", "max_ms": 2000, "max_queries": 15},
    {"name": "webseiten.checks", "label": "Webseiten: Verlauf einer Seite", "path": _checks, "max_ms": 300,
     "max_queries": 15},
]
