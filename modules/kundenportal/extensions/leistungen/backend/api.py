"""
Leistungen im Kunden-Portal. Jede Anfrage holt zuerst die Organisation des Portal-Kontos
(`require_subject`) und reicht sie an `modules/leistungen/public/` weiter - dort steht, was ein
Kunde sehen darf (freigegeben, nicht geplant, ohne Notizen und Belege).

Seit 25.10.2026 nach Projekten gruppiert: dazu die Projekte der Organisation aus
`modules/projekte/public/` (nur freigegebene, die Prüfung steht dort). Eine Leistung, deren Projekt
nicht darunter ist (fremd, intern, gelöscht), kommt ohne Projekt heraus - der Kunde erfährt so nichts
über Projekte, die er nicht sieht.

Rechte je Zugang (0.5, `portal_scope`): wer nur ausgewählte Projekte sieht, sieht nur deren
Leistungen - eine Leistung ohne Projekt nur, wer alle sieht. Die Nummern der Rechnungen an einer
Leistung nur, wenn der Zugang Rechnungen sieht. Dem Portal meldet die Erweiterung, welche Rechnungen an
den Leistungen hängen, die ein Zugang sieht (`InvoiceSource`) - daraus wird „Rechnungen ihrer Projekte“.
"""

from ninja import Router
from ninja.security import django_auth

from modules.kundenportal.public import portal_scope
from modules.leistungen.public import customer_services
from modules.projekte.public import customer_projects

router = Router(auth=django_auth)

#: Was das Team in der Kundenansicht braucht, um dasselbe zu sehen: Leistungen und ihre Projekte.
SEES = ("leistungen", "projekte")

#: Was der Kopf einer Gruppe braucht - Beschreibung, Termine und Meilensteine stehen auf der Projektseite.
PROJECT_FIELDS = ("id", "number", "name", "status", "tasks_total", "tasks_done")


class InvoiceSource:
    """Für „Rechnungen ihrer Projekte“ (`register_invoice_source`): die Nummern an den Leistungen, die der Zugang sieht."""

    def invoice_numbers(self, organization_id, scope) -> set[str]:
        return {str(number) for service in scope.visible_services(customer_services(organization_id, scope.company_id))
                for number in service.get("invoice_numbers") or []}


def _rows(scope) -> tuple[list[dict], list[dict]]:
    """Leistungen und freigegebene Projekte, wie `services` sie liefert - so weit der Zugang sie sieht."""
    organization = scope.organization_id
    projects = [{key: project[key] for key in PROJECT_FIELDS} for project in customer_projects(organization, scope.company_id)
                if scope.allows_project(project["id"])]
    shown = {project["id"] for project in projects}
    invoices = scope.invoice_filter()
    rows = [
        {**service, "project_id": service.get("project_id") if service.get("project_id") in shown else None,
         "invoice_numbers": [n for n in service.get("invoice_numbers") or [] if invoices is None or n in invoices]}
        for service in scope.visible_services(customer_services(organization, scope.company_id))
    ]
    return rows, projects


def summary(scope) -> str:
    """Die Leistungen in Worten fuer die KI im Portal (`register_portal_summary`) - ohne Preise und Belege."""
    from core.backend.i18n import tr

    rows, projects = _rows(scope)
    names = {p["id"]: f"{p['number']} {p['name']}".strip() for p in projects}
    lines = []
    for service in rows[:30]:
        parts = [service["title"] or service.get("product") or ""]
        if service.get("product") and service["product"] != service["title"]:
            parts.append(service["product"])
        parts.append(tr("Status: {status}", status=service["status"]))
        if service.get("project_id") in names:
            parts.append(tr("Projekt: {name}", name=names[service["project_id"]]))
        if service.get("start_date"):
            parts.append(tr("seit {date}", date=service["start_date"]))
        if service.get("end_date"):
            parts.append(tr("bis {date}", date=service["end_date"]))
        lines.append("- " + ", ".join(p for p in parts if p))
    return "\n".join(lines)


@router.get("")
def services(request):
    """Die Leistungen der eigenen Organisation, laufende zuerst, und ihre freigegebenen Projekte - so weit der Zugang sie sieht."""
    scope = portal_scope(request, preview_modules=SEES)
    rows, projects = _rows(scope)
    return {"services": rows, "projects": projects}
