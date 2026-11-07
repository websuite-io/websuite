"""
Messpunkte von Mail für den Leistungstest (Core 1.3.8, `register_load_check`) - aus Sicht des Administrators,
mit 20 000 Mails im Postfach „Support“ (`demo.bulk`). Ziel aus dem Plan: der Eingang, die Suche und eine
Unterhaltung öffnen sich flüssig.
"""


def _one_thread(context):
    from .models import Message

    found = Message.objects.filter(thread_key__startswith="<lt-").order_by("-date").values_list("pk", flat=True).first()
    return f"/api/mail/threads/{found}" if found else None


CHECKS = [
    {"name": "mail.eingang", "label": "Mail: Eingang (neueste Unterhaltungen)", "path": "/api/mail/threads",
     "max_ms": 1000, "max_queries": 15},
    {"name": "mail.ohne_zuordnung", "label": "Mail: Eingang ohne Zuordnung", "path": "/api/mail/threads?filter=unassigned",
     "max_ms": 1500, "max_queries": 15},
    {"name": "mail.suche", "label": "Mail: Suche im Eingang", "path": "/api/mail/threads?q=Rechnung",
     "max_ms": 1500, "max_queries": 15},
    {"name": "mail.unterhaltung", "label": "Mail: eine Unterhaltung öffnen", "path": _one_thread,
     "max_ms": 300, "max_queries": 20},
]
