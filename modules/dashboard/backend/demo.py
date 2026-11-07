"""
Demo-Daten des Dashboards (Core 1.3.7) - die Anordnung fuer die Demo-Konten: die Startseite und ein
Board „Kennzahlen“ mit den Auswertungen, die das KPI angelegt hat (`context.results["kpi"]`).
Gespeichert wie jede Anordnung in den Modul-Einstellungen des Kontos (geprueft von `state.py`).
"""

from __future__ import annotations

from core.backend.i18n import tr_later
from core.backend.platform.models import ModuleSettings

from .state import MODULE, check_state


def layout(insights: list[dict]) -> dict:
    home = [{"id": "w-demo-leads", "type": "crm.leads", "w": 3, "h": 2},
            {"id": "w-demo-due", "type": "scripts.due", "w": 3, "h": 2},
            {"id": "w-demo-clock", "type": "dashboard.clock", "w": 3, "h": 2}]
    if insights:
        home.append({"id": "w-demo-funnel", "type": "kpi.insight", "w": 6, "h": 3,
                     "config": {"insight": insights[0]["id"]}})
    boards = [{"id": "b-demo-start", "name": "Dashboard", "widgets": home}]
    if insights:
        boards.append({"id": "b-demo-kpi", "name": "Kennzahlen", "widgets": [
            {"id": f"w-demo-kpi-{n}", "type": "kpi.insight", "w": 6, "h": 3, "config": {"insight": item["id"]}}
            for n, item in enumerate(insights)]})
    state = {"version": 1, "active": "b-demo-start", "boards": boards}
    check_state(state)
    return state


#: Vorlagen des Administrators (0.4) - eine davon ist die Vorgabe für neue Konten seiner Gruppen.
TEMPLATES = [
    ("Vertrieb", "Leads, fällige Übungen und die Uhr", [
        {"id": "w-tpl-leads", "type": "crm.leads", "w": 6, "h": 3},
        {"id": "w-tpl-due", "type": "scripts.due", "w": 3, "h": 2},
        {"id": "w-tpl-clock", "type": "dashboard.clock", "w": 3, "h": 2}], True),
    ("Technik", "Apps und Aufgaben für den Betrieb", [
        {"id": "w-tpl-apps", "type": "dashboard.apps", "w": 6, "h": 3},
        {"id": "w-tpl-tasks", "type": "dashboard.tasks", "w": 6, "h": 3,
         "config": {"tasks": [{"id": "t-1", "text": "Sicherung prüfen", "done": False},
                              {"id": "t-2", "text": "Updates einspielen", "done": True}]}}], False),
]


def create(context) -> dict:
    from django.contrib.auth.models import Group
    from django.utils import timezone

    from core.backend.platform.models import Share

    from .models import BoardTemplate

    state = layout(context.results.get("kpi", {}).get("insights", []))
    users = [context.admin, context.team]
    for user in users:
        ModuleSettings.objects.update_or_create(user=user, module=MODULE, defaults={"values": state})
    groups = list(Group.objects.filter(user=context.team))
    for name, description, widgets, default in TEMPLATES:
        template, _ = BoardTemplate.objects.update_or_create(
            user=context.admin, name=name,
            defaults={"description": description, "widgets": widgets, "default_since": timezone.now() if default else None})
        for group in groups:
            Share.objects.get_or_create(table="dashboard_templates", row_id=template.pk, group=group.name,
                                        defaults={"level": Share.READ})
    return {"summary": tr_later("{boards} Boards für {users} Konten", boards=len(state["boards"]), users=len(users))}


def clear(context) -> None:
    from core.backend.platform.models import Share

    from .models import BoardTemplate

    ModuleSettings.objects.filter(user__in=[context.admin, context.team], module=MODULE).delete()
    templates = BoardTemplate.objects.filter(user=context.admin, name__in=[t[0] for t in TEMPLATES])
    Share.objects.filter(table="dashboard_templates", row_id__in=list(templates.values_list("pk", flat=True))).delete()
    templates.delete()
