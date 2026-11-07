"""
Vorlagen fuer Auswertungen - mit einem Klick angelegt, danach frei veraenderbar.

Jede Vorlage gehoert zu dem Modul, dessen Ereignisse sie auswertet; angeboten wird sie nur, wenn
es eingeschaltet ist - und nur dem, der das Modul sieht (`is_allowed`): dessen Ereignisse liest er ohnehin
nicht (`event_query.hidden_sources`), die Vorlage bliebe leer. Den Namen uebersetzt der Browser (`name_key` in den Texten von KPI).
Beschreibungen wie im Baukasten (`core/backend/platform/event_query.py`).
"""

from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled

LEAD_STEPS = (("quali_call", "Quali-Call"), ("mehrwert_call", "Mehrwert-Call"), ("closing_call", "Closing-Call"),
              ("kunde", "Kunde"))

TEMPLATES = [
    {
        # Seit CRM 0.7 (Stufe 2) zaehlt der Trichter Organisationen - sie fuehren den Status. Wer die
        # Vorlage frueher angelegt hat, behaelt seine Auswertung auf den Lead-Ereignissen; das CRM meldet sie bis 1.0 als Alias der Organisation.
        "id": "vertriebstrichter", "module": "crm", "name_key": "kpi.template.salesFunnel",
        "spec": {"type": "funnel", "days": 90, "window_days": 90, "steps": [
            {"kind": "crm.organization.created", "case": "subject", "label": "Lead"},
            *({"kind": "crm.organization.status_changed", "case": "subject", "label": label,
               "filters": [{"key": "prop:status_to", "op": "eq", "value": status}]} for status, label in LEAD_STEPS),
        ]},
    },
    {
        "id": "ticket_antwort", "module": "tickets", "name_key": "kpi.template.ticketResponse",
        "spec": {"type": "duration", "days": 90,
                 "from": {"kind": "tickets.ticket.created", "case": "subject"},
                 "to": {"kind": "tickets.ticket.commented", "case": "subject", "filters": [
                     {"key": "prop:public", "op": "eq", "value": "True"},
                     {"key": "prop:from_customer", "op": "eq", "value": "False"}]}},
    },
    {
        "id": "ticket_loesung", "module": "tickets", "name_key": "kpi.template.ticketResolution",
        "spec": {"type": "duration", "days": 90,
                 "from": {"kind": "tickets.ticket.created", "case": "subject"},
                 "to": {"kind": "tickets.ticket.closed", "case": "subject"}},
    },
    {
        # Ticket 0.7, Erweiterung `tickets.zufriedenheit`: Schnitt der Sterne je Woche.
        "id": "ticket_zufriedenheit", "module": "tickets.zufriedenheit", "name_key": "kpi.template.ticketSatisfaction",
        "spec": {"type": "timeseries", "days": 90, "interval": "week", "metric": "avg", "field": "prop:score",
                 "kinds": ["tickets.rating.submitted"], "filters": []},
    },
    {
        "id": "app_ausfaelle", "module": "libreworkspace", "name_key": "kpi.template.appOutages",
        "spec": {"type": "timeseries", "days": 90, "interval": "week", "metric": "count",
                 "kinds": ["libreworkspace.app.health_changed"], "group_by": "prop:app",
                 "filters": [{"key": "prop:to", "op": "neq", "value": "healthy"},
                             {"key": "prop:to", "op": "neq", "value": "running"}]},
    },
    {
        "id": "webseiten_ausfaelle", "module": "webseiten", "name_key": "kpi.template.siteOutages",
        "spec": {"type": "timeseries", "days": 90, "interval": "week", "metric": "count",
                 "kinds": ["webseiten.site.status_changed"], "group_by": "prop:name",
                 "filters": [{"key": "prop:to", "op": "eq", "value": "error"}]},
    },
    {
        "id": "aufgaben_fehler", "module": "core", "name_key": "kpi.template.scheduleFailures",
        "spec": {"type": "timeseries", "days": 30, "interval": "day", "metric": "count",
                 "kinds": ["core.schedule.failed"], "group_by": "prop:id", "filters": []},
    },
]


def available(user=None) -> list[dict]:
    """Die Vorlagen der eingeschalteten Module; mit `user` nur die der Module, die das Konto sieht."""
    return [t for t in TEMPLATES if (t["module"] == "core" or is_enabled(t["module"]))
            and (user is None or is_allowed(user, t["module"]))]
