"""
Messpunkte des Kunden-Portals für den Leistungstest (Core 1.3.8, `register_load_check`) - aus Sicht des
Zugangs `kunde-demo`, dessen Organisation im Leistungstest 5 000 Anliegen bekommt (`demo.bulk`). Ziel aus
dem Plan für 1.0: blättert flüssig.
"""


def _customer(context):
    from core.backend.platform.models import PortalAccount

    from .management.commands.kundenportal_demo import USERNAME

    account = PortalAccount.objects.select_related("user").filter(module="kundenportal", user__username=USERNAME).first()
    return account.user if account else None


def _one_ticket(context):
    from core.backend.platform.models import PortalAccount
    from modules.tickets.public import Ticket

    from .management.commands.kundenportal_demo import USERNAME

    account = PortalAccount.objects.filter(module="kundenportal", user__username=USERNAME).first()
    if account is None:
        return None
    found = Ticket.objects.filter(organization_id=account.subject).order_by("-number").values_list("pk", flat=True).first()
    return f"/api/portal/tickets/{found}" if found else None


CHECKS = [
    {"name": "kundenportal.tickets", "label": "Portal: alle Anliegen der Organisation", "path": "/api/portal/tickets",
     "max_ms": 1500, "max_queries": 20},
    {"name": "kundenportal.tickets.open", "label": "Portal: offene Anliegen", "path": "/api/portal/tickets?state=open",
     "max_ms": 1500, "max_queries": 20},
    {"name": "kundenportal.tickets.search", "label": "Portal: Suche in den Anliegen", "path": "/api/portal/tickets?q=Drucker",
     "max_ms": 1500, "max_queries": 20},
    {"name": "kundenportal.ticket", "label": "Portal: ein Anliegen mit Verlauf", "path": _one_ticket,
     "max_ms": 300, "max_queries": 25},
    {"name": "kundenportal.me", "label": "Portal: wer bin ich", "path": "/api/portal/me", "max_ms": 200, "max_queries": 15},
]
