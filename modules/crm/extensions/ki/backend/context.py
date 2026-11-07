"""
Der Kontext einer Organisation für einen Vorschlag der KI - was für eine E-Mail an sie hilft.

Über `modules/crm/public` (`organization_brief`): Name, Status, Art, Branche, Ort, Ansprechpartner
und Kontakte mit Rolle - **ohne** Telefon, E-Mail-Adressen und Anschrift, die braucht kein Text -,
dazu die letzten Gespräche der Chronik (Anruf, E-Mail, Notiz), Notizen gekürzt.
"""

from datetime import datetime

from django.core.exceptions import ValidationError
from django.utils import timezone

from core.backend.i18n import tr
from core.backend.registry.access import is_allowed
from modules.crm.public import organization_brief, visible_organizations
from modules.ki.public import Context

MODULE = "crm.ki"
KIND = "crm.organization"
#: `email`: der Text einer E-Mail in der Chronik (Platz `crm.email.assist`).
FIELDS = ("email",)


#: Arten der Chronik und Status in der Sprache des Kontos - die Namen am Modell sind deutsch. Was hier
#: fehlt (die Namen der Pipeline wie „Quali-Call“), bleibt, wie es ist.
KINDS = {"call": lambda: tr("Anruf"), "email": lambda: tr("E-Mail"), "note": lambda: tr("Notiz")}
STATUS = {"kunde": lambda: tr("Kunde"), "unqualifiziert": lambda: tr("Unqualifizierte"),
          "gekuendigt": lambda: tr("Gekündigt"), "doppelt": lambda: tr("Doppelt"), "defekt": lambda: tr("Defekt"),
          "partner": lambda: tr("Zulieferer/Geschäftspartner")}


def _label(names: dict, value: str, fallback: str) -> str:
    return names[value]() if value in names else fallback


def _person(person: dict) -> str:
    return person["name"] + (f" ({person['role']})" if person["role"] else "")


def text_of(org: dict) -> str:
    lines = [tr("Organisation: {name}", name=org["name"]) + (f" ({org['display_id']})" if org["display_id"] else ""),
             tr("Status: {status}", status=_label(STATUS, org["status"], org["status_label"]))]
    for label, value in ((tr("Art"), org["kind"]), (tr("Branche"), org["industry"]), (tr("Ort"), org["city"])):
        if value:
            lines.append(f"{label}: {value}")
    if org["contact"] and org["contact"]["name"]:
        lines.append(tr("Ansprechpartner: {name}", name=_person(org["contact"])))
    others = [_person(c) for c in org["contacts"] if c["name"] and c != org["contact"]]
    if others:
        lines.append(tr("Weitere Kontakte: {names}", names=", ".join(others)))
    if org["activities"]:
        lines += ["", tr("Letzte Einträge der Chronik (neueste zuerst):")]
        for entry in org["activities"]:
            when = timezone.localtime(datetime.fromisoformat(entry["occurred_at"])).strftime("%d.%m.%Y")
            head = f"[{when}] {_label(KINDS, entry['kind'], entry['kind_label'])}" + (f": {entry['summary']}" if entry["summary"] else "")
            lines.append(head)
            if entry["notes"].strip():
                lines.append(entry["notes"].strip())
            lines.append("")
    return "\n".join(lines).strip()


def build(user, object_id: str, field: str, options: dict) -> Context | None:
    """
    Für das Team mit Zugang zum CRM und nur für eine Organisation, die das Konto sieht (getrennte
    Kartei: die seiner Unternehmen, wie `/api/db`) - sonst gibt es sie hier nicht (404).
    """
    if not is_allowed(user, "crm"):
        return None
    try:
        visible = visible_organizations(user).filter(pk=object_id).exists()
    except (ValueError, ValidationError):
        return None
    if not visible:
        return None
    org = organization_brief(object_id)
    if org is None:
        return None
    task = tr("Schreibe eine E-Mail an diese Organisation, als Mitglied des Teams. Sprich den Ansprechpartner "
              "an, wenn einer genannt ist. Beginne direkt mit der Anrede, ohne Betreffzeile.")
    return Context(title=org["name"], task=task, text=text_of(org))
