"""
Der Datenkatalog: was ein Modul oder eine Erweiterung an Daten liefert und abfragen laesst -
Einstellungen → Module und Apps → „Daten“ (`/api/modules/<id>/data`).

Alles kommt aus dem, was das Modul beim Start angemeldet hat (Registry), nicht aus einer eigenen
Liste: Ereignisse (mit Anzahl und letztem Zeitpunkt im Ereignisspeicher), Tabellen in `/api/db`
mit ihren Spalten, Verbindungen zu anderen Diensten mit ihren Feldern, Aufgaben nach Zeitplan und
die Schnittstellen unter `/api`. Was nicht angemeldet ist, steht hier nicht - deshalb melden auch
Quellen wie Ausfaelle ihre Ereignisse an.
"""

from django.db.models import Count, Max

from core.backend import registry


def catalog(module_id: str) -> dict:
    from .models import EventRecord

    events = [event for event in registry.EVENTS.values() if event.module == module_id]
    stats = {
        row["kind"]: row
        for row in EventRecord.objects.filter(kind__in=[e.name for e in events])
        .values("kind").annotate(count=Count("id"), last=Max("at"))
    }
    return {
        "events": [
            {
                "name": event.name,
                "label": event.label,
                "fields": sorted((event.example or {}).keys()),
                "example": event.example or {},
                "count": stats.get(event.name, {}).get("count", 0),
                "last_at": stats[event.name]["last"].isoformat() if event.name in stats else None,
            }
            for event in events
        ],
        "tables": [
            {
                "name": name,
                "columns": list(table.columns),
                "read_only": bool(table.read_only),
                "shared": table.scope == "shared",
            }
            for name, table in registry.all_tables().items()
            if registry.table_owner(name) == module_id
        ],
        "connections": [
            {
                "kind": kind.kind,
                "label": kind.label,
                "fields": [{"name": f.get("name"), "label": f.get("label"), "type": f.get("type")} for f in kind.fields],
            }
            for kind in registry.CONNECTION_KINDS.values()
            if module_id in kind.modules
        ],
        "schedules": [
            {"name": s.name, "label": s.label, "every_minutes": s.interval_minutes()}
            for s in registry.SCHEDULES.values()
            if s.module == module_id
        ],
        "apis": [f"/api{entry.prefix}" for entry in registry.ROUTERS if entry.module == module_id],
    }
