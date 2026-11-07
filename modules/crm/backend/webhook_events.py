"""
Die Ereignisse des CRM fuer andere Programme - als Webhook ueber den Core (`platform/events.py`).

Anders als `record_changed` (fuer Erweiterungen im selben Prozess) gehen diese hinaus, etwa an
eine Automation in n8n. Gesendet wird, was Menschen tun: angelegt, Statuswechsel, Anruf, E-Mail,
Notiz - nicht beim Einlesen einer Sicherung und nicht waehrend des Imports aus NocoDB
(`signals.importing()`), sonst kaemen tausend „Organisation angelegt" auf einmal.

Im Inhalt stehen Kennung und die wichtigsten Felder; mehr holt die Gegenseite ueber `/api/db`.

**Ohne Leads (CRM 0.9).** `crm.organization.created` geht erst beim Abschluss der Transaktion hinaus:
so steht der Ansprechpartner darin, den ein Formular oder „Person anlegen“ im selben Zug setzt.
`crm.lead.created` und `crm.lead.status_changed` gibt es noch **eine Version lang** (bis CRM 1.0) als
Alias - sie kommen mit den Ereignissen der Organisation, mit deren Inhalt und den alten Schluesseln
(`title`, `organization_id`, `organization_name`); `id` ist die der Organisation.
"""

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from core.backend.database.actor import acting_as, current_actor
from core.backend.platform.events import emit
from core.backend.registry import register_event

from .models import Activity, Contact, Organization
from .signals import _importing

ORGANIZATION = {"id": "12", "display_id": "O12", "name": "Muster GmbH", "email": "info@muster.de", "city": "Köln",
                "status": "lead", "source": "Kampagne", "assigned_to": "chef", "contact_id": "34",
                "contact_name": "Anna Muster", "contact_email": "anna@muster.de", "company_id": "56"}
CONTACT = {"id": "34", "display_id": "K34", "organization_id": "12", "organization_name": "Muster GmbH",
           "first_name": "Anna", "last_name": "Muster", "email": "anna@muster.de", "role": "Geschäftsführung",
           "company_id": "56"}
#: Die alten Ereignisse (bis CRM 1.0): Inhalt der Organisation, dazu die Schluessel des Leads.
LEAD_ALIAS = {**ORGANIZATION, "title": "Muster GmbH", "organization_id": "12", "organization_name": "Muster GmbH"}


def register() -> None:
    register_event("crm.organization.created", label="crm.events.organizationCreated", module="crm",
                   example=ORGANIZATION)
    register_event("crm.contact.created", label="crm.events.contactCreated", module="crm", example=CONTACT)
    # Veraltet seit CRM 0.9, bis 1.0 als Alias der Organisation (siehe oben).
    register_event("crm.lead.created", label="crm.events.leadCreated", module="crm", example=LEAD_ALIAS)
    register_event("crm.lead.status_changed", label="crm.events.leadStatusChanged", module="crm",
                   example={**LEAD_ALIAS, "status": "kunde", "status_from": "closing_call", "status_to": "kunde"})
    register_event("crm.organization.status_changed", label="crm.events.organizationStatusChanged", module="crm",
                   example={**ORGANIZATION, "status": "kunde", "status_from": "closing_call", "status_to": "kunde"})
    # CRM 0.8: eine Dublette ging in dieser Organisation auf - `merged_from` ist die alte Kennung.
    register_event("crm.organization.merged", label="crm.events.organizationMerged", module="crm",
                   example={**ORGANIZATION, "merged_from": "99", "merged_from_display_id": "O99", "author": "chef"})
    register_event("crm.activity.created", label="crm.events.activityCreated", module="crm",
                   example={"id": "78", "kind": "call", "summary": "Erstgespräch", "notes": "",
                            "organization_id": "12", "organization_name": "Muster GmbH", "contact_id": "34",
                            "author": "chef", "company_id": "56"})


def _str(value) -> str:
    return "" if value is None else str(value)


def organization_data(org: Organization, company_id=None) -> dict:
    """
    Die Organisation mit dem Stand eines Unternehmens (CRM 0.8) - ohne `company_id` dem ihres
    Eigentuemers. `company_id` steht mit im Inhalt.
    """
    from django.contrib.auth import get_user_model

    from .states import state_of

    company_id = company_id or org.company_id
    state = state_of(org, company_id)
    contact = Contact.objects.filter(pk=state["contact_id"]).first() if state["contact_id"] else None
    assigned = get_user_model().objects.filter(pk=state["assigned_to_id"]).first() if state["assigned_to_id"] else None
    return {"id": _str(org.pk), "display_id": org.display_id, "name": org.name, "email": org.email, "city": org.city,
            "status": state["status"], "source": state["source"],
            "assigned_to": assigned.get_username() if assigned else "",
            "contact_id": _str(state["contact_id"]),
            "contact_name": f"{contact.first_name} {contact.last_name}".strip() if contact else "",
            "contact_email": contact.email if contact else "", "company_id": _str(company_id)}


def contact_data(contact: Contact) -> dict:
    return {"id": _str(contact.pk), "display_id": contact.display_id, "organization_id": _str(contact.organization_id),
            "organization_name": contact.organization.name, "first_name": contact.first_name,
            "last_name": contact.last_name, "email": contact.email, "role": contact.role,
            # Je Unternehmen (Core 1.3.5, Stufe 6): der Ereignisspeicher ordnet danach zu (KPI).
            "company_id": _str(contact.company_id)}


def lead_alias(data: dict) -> dict:
    """Der Inhalt der alten Lead-Ereignisse aus dem der Organisation (bis CRM 1.0)."""
    return {**data, "title": data["name"], "organization_id": data["id"], "organization_name": data["name"]}


def emit_organization_status_changed(org: Organization, company_id, old: str, new: str) -> None:
    data = {**organization_data(org, company_id), "status_from": old, "status_to": new}
    emit("crm.organization.status_changed", data)
    emit("crm.lead.status_changed", lead_alias(data))


def _emit_created(organization_id, actor) -> None:
    """Nach dem Commit: die Organisation, wie sie dann steht - mit dem Ansprechpartner aus demselben Zug."""
    org = Organization.objects.filter(pk=organization_id).first()
    if org is None:
        return
    with acting_as(actor):
        data = organization_data(org)
        emit("crm.organization.created", data)
        emit("crm.lead.created", lead_alias(data))


def emit_organization_merged(target: Organization, source_id: str, source_display_id: str, user) -> None:
    """Nach dem Zusammenfuehren (`merge.py`) - die Organisation, die bleibt, und die Kennung der alten."""
    emit("crm.organization.merged", {**organization_data(target), "merged_from": source_id,
                                     "merged_from_display_id": source_display_id,
                                     "author": user.get_username() if getattr(user, "is_authenticated", False) else ""})


@receiver(post_save, sender=Organization, dispatch_uid="crm_webhook_organization")
@receiver(post_save, sender=Contact, dispatch_uid="crm_webhook_contact")
def created(sender, instance, created, raw=False, **kwargs):
    if not created or raw or _importing.get():
        return
    if sender is Organization:
        organization_id, actor = instance.pk, current_actor()
        transaction.on_commit(lambda: _emit_created(organization_id, actor))
    else:
        emit("crm.contact.created", contact_data(instance))


@receiver(post_save, sender=Activity, dispatch_uid="crm_webhook_activity")
def activity(sender, instance, created, raw=False, **kwargs):
    """Der Statuswechsel steht als Eintrag in der Chronik - dort ist er sicher erkannt."""
    if not created or raw or _importing.get():
        return
    if instance.kind == Activity.STATUS_CHANGE:
        emit_organization_status_changed(instance.organization, instance.company_id, instance.status_from,
                                         instance.status_to)
    elif instance.kind in (Activity.CALL, Activity.EMAIL, Activity.NOTE):
        emit("crm.activity.created", {
            "id": _str(instance.pk), "kind": instance.kind, "summary": instance.summary,
            "notes": instance.notes,
            "organization_id": _str(instance.organization_id), "organization_name": instance.organization.name,
            "contact_id": _str(instance.contact_id),
            "author": instance.user.get_username() if instance.user_id else "",
            "company_id": _str(instance.company_id),
        })
