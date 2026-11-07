"""
Messpunkte von „Skript üben“ fuer den Leistungstest (Core 1.3.8, `register_load_check`) - die Liste,
wie sie die Seite laedt, und der Lernstand dazu. Ziel: 500 Skripte je Konto (`test_team.py`).
"""

CHECKS = [
    {"name": "scripts.list", "label": "Skripte: Liste", "path": "/api/db/scripts?order=updated_at.desc",
     "max_ms": 1000, "max_queries": 15},
    {"name": "scripts.overview", "label": "Skripte: Lernstand je Skript für die Liste", "path": "/api/scripts/overview",
     "max_ms": 1000, "max_queries": 10},
    {"name": "scripts.search", "label": "Skripte: Suche im Text der Abschnitte",
     "path": "/api/db/script_sections?select=script_id&q=Termin&limit=5000", "max_ms": 1000, "max_queries": 15},
    {"name": "scripts.storage", "label": "Skripte: Platz der Aufnahmen", "path": "/api/scripts/storage",
     "max_ms": 500, "max_queries": 10},
]
