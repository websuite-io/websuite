"""
`GET /api/events` - die Ereignisse der eingeschalteten Module (Name, Modul, Beispiel).

Fuer jedes angemeldete Konto lesbar: Automationen waehlt daraus, worauf eine Regel hoert. Die
Abonnements nach aussen verwaltet die Core-Erweiterung `core.webhooks` (`/api/webhooks`).
"""

from ninja import Router

from . import events

router = Router()


def event_info(event) -> dict:
    return {"name": event.name, "label": event.label, "module": event.module, "example": event.example}


@router.get("/events")
def list_events(request):
    return {"events": [event_info(event) for event in events.available_events()]}
