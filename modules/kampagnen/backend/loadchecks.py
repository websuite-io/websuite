"""
Messpunkte der Kampagnen für den Leistungstest (Core 1.3.8, `register_load_check`) - die Übersicht je Kampagne
und je Quelle, die Einsendungen, wie die Seite sie lädt (50 mit Zahl, Filter, Suche), und die Formulare.
Im Leistungstest gibt es 50 000 Einsendungen an den Organisationen der Masse des CRM (`demo.bulk`).
"""

LIST = "/api/db/kampagnen_attributions?select=*&count=exact"

CHECKS = [
    {"name": "kampagnen.overview", "label": "Kampagnen: Übersicht je Kampagne (90 Tage)",
     "path": "/api/kampagnen/overview?days=90&by=campaign", "max_ms": 1500, "max_queries": 20},
    {"name": "kampagnen.overview.year", "label": "Kampagnen: Übersicht je Quelle (ein Jahr)",
     "path": "/api/kampagnen/overview?days=365&by=source", "max_ms": 2000, "max_queries": 20},
    {"name": "kampagnen.submissions", "label": "Kampagnen: Einsendungen (50, mit Zahl)",
     "path": f"{LIST}&order=created_at.desc&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "kampagnen.submissions.filter", "label": "Kampagnen: Einsendungen einer Kampagne",
     "path": f"{LIST}&utm_campaign=ilike.kampagne-042&order=created_at.desc&limit=50", "max_ms": 1000,
     "max_queries": 15},
    {"name": "kampagnen.submissions.search", "label": "Kampagnen: Suche in den Einsendungen",
     "path": f"{LIST}&q=Technik&order=created_at.desc&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "kampagnen.forms", "label": "Kampagnen: Formulare", "path": "/api/kampagnen/forms",
     "max_ms": 300, "max_queries": 15},
]
