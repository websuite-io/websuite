"""
Messpunkte des KPI fuer den Leistungstest (Core 1.3.8, `register_load_check`) - die Vorlagen ueber den
Ereignisspeicher (Erste Antwort, Loesungszeit, Vertriebstrichter).
"""

from .templates import TEMPLATES


def _spec(template_id):
    def body(context):
        return next(t["spec"] for t in TEMPLATES if t["id"] == template_id)

    return body


CHECKS = [
    {"name": "kpi.ticket_antwort", "label": "KPI: Erste Antwort (90 Tage)", "path": "/api/kpi/query", "method": "POST",
     "body": _spec("ticket_antwort"), "max_ms": 3000, "max_queries": 20},
    {"name": "kpi.ticket_loesung", "label": "KPI: Lösungszeit (90 Tage)", "path": "/api/kpi/query", "method": "POST",
     "body": _spec("ticket_loesung"), "max_ms": 3000, "max_queries": 20},
    {"name": "kpi.vertriebstrichter", "label": "KPI: Vertriebstrichter (90 Tage)", "path": "/api/kpi/query",
     "method": "POST", "body": _spec("vertriebstrichter"), "max_ms": 3000, "max_queries": 20},
]
