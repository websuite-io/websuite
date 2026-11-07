"""
Messpunkte der KI für den Leistungstest (Core 1.3.8, `register_load_check`) - aus Sicht des Administrators,
der im Leistungstest 1 000 Unterhaltungen und eine lange mit 400 Nachrichten hat (`demo.bulk`). Ziel aus
dem Plan für 1.0: die Liste und eine lange Unterhaltung öffnen sich flüssig.
"""


def _long(context):
    from .demo import LONG_TITLE
    from .models import Conversation

    found = Conversation.objects.filter(title=LONG_TITLE).values_list("pk", flat=True).first()
    return f"/api/ki/conversations/{found}" if found else None


CHECKS = [
    {"name": "ki.unterhaltungen", "label": "KI: Liste der Unterhaltungen", "path": "/api/ki/conversations",
     "max_ms": 500, "max_queries": 15},
    {"name": "ki.unterhaltung", "label": "KI: lange Unterhaltung öffnen (400 Nachrichten)", "path": _long,
     "max_ms": 800, "max_queries": 20},
    {"name": "ki.status", "label": "KI: geht der Chat (Knopf unten rechts)", "path": "/api/ki/status",
     "max_ms": 150, "max_queries": 15},
]
