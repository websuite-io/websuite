"""
Mails an Organisationen haengen - nach dem Absender, und als Ziel fuer „Zuordnen“ von Hand.

Reihenfolge beim Zuordnen einer neuen Mail (nur empfangene, nie automatische wie Abwesenheiten):

1. ein Kontakt mit genau dieser Adresse → seine Organisation,
2. eine Organisation mit genau dieser Adresse,
3. eine Organisation, deren Website oder Adresse dieselbe Domain hat - ohne Freemailer und nur,
   wenn genau eine passt.

Der Absender ist **nur ein Hinweis zur Zuordnung**, kein Ausweis: er gibt keine Rechte. Hat der
Mailserver ihn nicht bestaetigt (`sender_trusted`, Einstellung am Postfach „Absender prüfen“), wird
nichts automatisch zugeordnet - das Team ordnet von Hand zu. Gehoert das
Postfach einem Unternehmen und fuehrt das CRM die Kartei getrennt, kommt nur eine Organisation dieses
Unternehmens in Frage (`organization_fits_company`).
"""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError
from django.db.models import Q

from modules.crm.public import Organization, contact_by_email, organization_fits_company, visible_organizations
from modules.mail.public import link_message

TARGET = "crm.organization"
#: Adressen bei diesen Anbietern sagen nichts ueber die Firma.
FREEMAIL = {
    "gmail.com", "googlemail.com", "web.de", "gmx.de", "gmx.net", "gmx.at", "gmx.ch", "t-online.de",
    "outlook.com", "outlook.de", "hotmail.com", "hotmail.de", "live.com", "live.de", "yahoo.com", "yahoo.de",
    "icloud.com", "me.com", "aol.com", "freenet.de", "posteo.de", "mailbox.org", "proton.me", "protonmail.com",
}


def domain_of(text: str) -> str:
    text = (text or "").strip().lower()
    if "@" in text:
        text = text.rsplit("@", 1)[1]
    else:
        text = re.sub(r"^[a-z][a-z0-9+.-]*://", "", text).split("/", 1)[0].split("?", 1)[0]
    text = text.split(":", 1)[0].strip(".")
    text = text[4:] if text.startswith("www.") else text
    return "" if "." not in text or text in FREEMAIL else text


def _fits(organization_id, message: dict) -> bool:
    return message.get("all_companies") or organization_fits_company(organization_id, message.get("company_id"))


def organization_for(message: dict) -> str | None:
    address = (message.get("from_addr") or "").lower()
    if not address or message.get("sender_trusted") is not True:
        return None
    found = contact_by_email(address)
    if found and _fits(found["organization_id"], message):
        return found["organization_id"]
    domain = domain_of(address)
    if not domain:
        return None
    candidates = Organization.objects.filter(Q(website__icontains=domain) | Q(email__iendswith="@" + domain))
    matching = [str(pk) for pk, website, email in candidates.values_list("pk", "website", "email")[:20]
                if domain_of(website) == domain or domain_of(email) == domain]
    matching = [pk for pk in matching if _fits(pk, message)]
    return matching[0] if len(matching) == 1 else None


def on_received(sender, message: dict, **kwargs) -> None:
    """Eine neue Mail an die Organisation ihres Absenders - automatische Mails bleiben ohne."""
    if message.get("direction") != "in" or message.get("automatic"):
        return
    organization_id = organization_for(message)
    if organization_id:
        name = Organization.objects.filter(pk=organization_id).values_list("name", flat=True).first() or ""
        link_message(message["id"], TARGET, organization_id, label=name, auto=True)


# --- Ziel fuer „Zuordnen“ in der App Mail ---------------------------------------------------------


def search(user, text: str, limit: int) -> list[dict]:
    query = visible_organizations(user)
    if text:
        query = query.filter(Q(name__icontains=text) | Q(email__icontains=text) | Q(website__icontains=text))
    return [{"id": str(pk), "label": name, "detail": display or ""}
            for pk, name, display in query.order_by("name").values_list("pk", "name", "display_id")[:limit]]


def describe(target_id) -> dict | None:
    try:
        name = Organization.objects.filter(pk=target_id).values_list("name", flat=True).first()
    except (ValueError, ValidationError):
        return None
    return {"label": name, "href": f"/crm/organisation/{target_id}"} if name else None


def visible(user, target_id) -> bool:
    """Sieht das Konto die Organisation (Unternehmen, Freigabe des CRM) - sonst zeigt die Mail die Zuordnung nicht."""
    try:
        return visible_organizations(user).filter(pk=target_id).exists()
    except (ValueError, ValidationError):
        return False


def allowed(user, target_id) -> bool:
    """
    Eine Mail an eine Organisation haengen ist Schreiben im CRM: Modul nutzbar, Schreibrecht in der
    Tabelle und die Organisation aenderbar - wie `/api/db`.
    """
    from core.backend.database.db_api import access_level, base_queryset, missing_write_rights
    from core.backend.platform.module_gate import module_usable
    from core.backend.registry import TABLES

    table = TABLES.get("crm_organizations")
    if table is None or not module_usable(user, "crm") or access_level(table, user) != "write":
        return False
    if missing_write_rights(table, user, dict.fromkeys(table.write_rights or ())):
        return False
    try:
        return base_queryset(table, user, write=True).filter(pk=target_id).exists()
    except (ValueError, ValidationError):
        return False
