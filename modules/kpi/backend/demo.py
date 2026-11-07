"""
Demo-Daten des KPI (Core 1.3.7) - gespeicherte Auswertungen ueber die Ereignisse, die CRM und
Tickets mit Datum in den Ereignisspeicher geschrieben haben (die letzten 90 Tage): Vertriebstrichter,
neue Organisationen je Woche, erste Antwort und Loesungszeit der Tickets. Nur, was zu eingeschalteten
Modulen gehoert (`templates.available`). Das Dashboard legt sie als Demo-Board auf
(`context.results["kpi"]["insights"]`). Geloescht wird mit der Vorgabe (alle Auswertungen).
"""

from __future__ import annotations

from core.backend.i18n import tr_later
from core.backend.registry.state import is_enabled

from .models import Insight
from .templates import available

#: Vorlage -> Name in der Demo.
NAMES = {"vertriebstrichter": "Vertriebstrichter", "ticket_antwort": "Erste Antwort auf Tickets",
         "ticket_loesung": "Zeit bis zur Lösung eines Tickets"}

NEW_ORGANIZATIONS = {"type": "timeseries", "days": 90, "interval": "week", "metric": "count",
                     "kinds": ["crm.organization.created"], "group_by": "", "filters": []}


def create(context) -> dict:
    insights = []
    for template in available():
        if template["id"] in NAMES:
            insights.append(Insight.objects.create(name=NAMES[template["id"]], spec=template["spec"],
                                                   user=context.admin, shared=True))
    if is_enabled("crm"):
        insights.insert(1, Insight.objects.create(name="Neue Organisationen je Woche", spec=NEW_ORGANIZATIONS,
                                                  user=context.admin, shared=True))
    return {"summary": tr_later("{count} Auswertungen", count=len(insights)),
            "insights": [{"id": str(i.pk), "name": i.name} for i in insights]}
