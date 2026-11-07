"""
Demo-Daten der Automationen (Core 1.3.7) - ein paar eigene Regeln zum Ansehen, **alle aus**: auf
einer Demo soll keine Regel von selbst Mails oder Webhooks ausloesen (nach aussen geht dort ohnehin
nichts, `settings.DEMO`). Nur Regeln zu Ereignissen eingeschalteter Module. Geloescht wird mit der
Vorgabe (Regeln, Laeufe, eingespielte Vorlagen).
"""

from __future__ import annotations

from core.backend.i18n import tr_later
from core.backend.registry import EVENTS

from .models import Rule
from .rules import clean

RULES = [
    {"name": "Neue Organisation: Mail an den Vertrieb", "trigger": "event", "event": "crm.organization.created",
     "action": "email", "config": {"to": "vertrieb@example.com", "subject": "Neue Organisation: {{data.name}}",
                                   "text": "Bitte innerhalb eines Tages anrufen."}},
    {"name": "Dringendes Ticket: Bereitschaft informieren", "trigger": "event", "event": "tickets.ticket.created",
     "conditions": [{"field": "priority", "op": "eq", "value": "high"}],
     "action": "email", "config": {"to": "bereitschaft@example.com", "subject": "Dringend: {{data.title}}"}},
    {"name": "Wochenbericht am Montag", "trigger": "schedule", "time": "08:00", "weekdays": [0],
     "action": "email", "config": {"to": "team@example.com", "subject": "Die Woche im Überblick"}},
]

#: Ein Webhook - ohne `clean`, weil die Pruefung der Adresse ins Netz fragt; er bleibt ohnehin aus.
WEBHOOK = {"name": "Kunde gewonnen: an die Buchhaltung melden", "event": "crm.organization.status_changed",
           "conditions": [{"field": "status_to", "op": "eq", "value": "kunde"}],
           "url": "https://hooks.example.com/demo/kunde-gewonnen"}


def create(context) -> dict:
    rules = []
    for body in RULES:
        if body["trigger"] == "event" and body["event"] not in EVENTS:
            continue
        values = clean({**body, "enabled": False})
        rules.append(Rule.objects.create(created_by=context.admin, **values))
    if WEBHOOK["event"] in EVENTS:
        rules.append(Rule.objects.create(
            created_by=context.admin, name=WEBHOOK["name"], enabled=False, trigger=Rule.EVENT, event=WEBHOOK["event"],
            conditions=WEBHOOK["conditions"], action=Rule.WEBHOOK, config={"url": WEBHOOK["url"]}))
    return {"summary": tr_later("{count} Regeln (aus)", count=len(rules))}
