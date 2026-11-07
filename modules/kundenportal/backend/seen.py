"""
Ungelesen im Portal (Kunden-Portal 0.4): je Zugang und Anliegen, wann er es zuletzt geoeffnet hat.

Neu ist ein Anliegen, wenn das Team danach etwas getan hat, das der Kunde sieht - eine Antwort,
ein Statuswechsel (`team_activity_at` aus `modules/tickets/public/`). Was der Kunde selbst schreibt,
ist nie neu fuer ihn. Gemerkt wird in den Einstellungen des Moduls am Konto (`ModuleSettings` des
Core, `{"seen": {"<ticket>": "<zeit>"}}`) - eine eigene Tabelle braucht es dafuer nicht. Je Zugang,
nicht je Organisation: was die Kollegin gelesen hat, ist fuer mich trotzdem neu.
"""

from datetime import datetime

from django.utils import timezone

from core.backend.platform.models import ModuleSettings
from core.backend.platform.portal import portal_account

MODULE = "kundenportal"

#: So viele Anliegen merkt sich ein Zugang - die zuletzt geoeffneten bleiben.
KEEP = 500


def _row(user) -> ModuleSettings:
    return ModuleSettings.objects.get_or_create(user=user, module=MODULE)[0]


def seen_map(user) -> dict[str, str]:
    row = ModuleSettings.objects.filter(user=user, module=MODULE).first()
    seen = (row.values or {}).get("seen") if row else None
    return seen if isinstance(seen, dict) else {}


def mark_seen(user, ticket_id: str) -> None:
    row = _row(user)
    values = dict(row.values or {})
    seen = dict(values.get("seen") or {})
    seen.pop(ticket_id, None)
    seen[ticket_id] = timezone.now().isoformat()
    values["seen"] = dict(list(seen.items())[-KEEP:])
    row.values = values
    row.save(update_fields=["values", "updated_at"])


def with_unread(tickets: list[dict], user) -> list[dict]:
    """
    `unread` an jedem Anliegen: hat das Team etwas getan, seit dieser Zugang es zuletzt sah? Nie
    geoeffnet zaehlt ab dem Anlegen des Zugangs - ein neuer Zugang beginnt nicht mit lauter Neuem.
    """
    seen = seen_map(user)
    account = portal_account(user)
    since = account.created_at if account else None
    out = []
    for ticket in tickets:
        activity = ticket.get("team_activity_at")
        last = datetime.fromisoformat(seen[ticket["id"]]) if ticket["id"] in seen else since
        unread = bool(activity) and (last is None or datetime.fromisoformat(activity) > last)
        out.append({**ticket, "unread": unread})
    return out
