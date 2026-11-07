"""
Der Kontext eines Tickets für einen Vorschlag der KI - was für eine Antwort an den Kunden hilft.

Nur, was das Team auf der Seite des Tickets ohnehin liest, über `modules/tickets/public`
(`team_ticket`). Ohne Schalter nur, was auch der Kunde sieht (Beschreibung, Antworten an ihn und
von ihm) - interne Notizen erst, wenn das Konto sie eigens mitschickt (`internal`).
"""

from datetime import datetime

from django.utils import timezone

from core.backend.i18n import tr
from core.backend.registry.access import is_allowed
from modules.ki.public import Context
from modules.tickets.public import team_ticket

MODULE = "tickets.ki"
KIND = "tickets.ticket"
#: `reply`: das Antwortfeld unter dem Verlauf (Platz `tickets.reply.assist`).
FIELDS = ("reply",)


#: Die Status in der Sprache des Kontos - die Namen am Modell sind deutsch.
STATUS = {"open": lambda: tr("Offen"), "in_progress": lambda: tr("In Arbeit"), "waiting": lambda: tr("Wartet"),
          "done": lambda: tr("Erledigt")}


def _when(iso: str) -> str:
    return timezone.localtime(datetime.fromisoformat(iso)).strftime("%d.%m.%Y")


def _who(comment: dict) -> str:
    if comment["from_customer"]:
        return tr("Kunde") + (f" {comment['author']}" if comment["author"] else "")
    who = tr("Team") + (f" ({comment['author']})" if comment["author"] else "")
    return who if comment["public"] else who + ", " + tr("interne Notiz")


def text_of(ticket: dict) -> str:
    lines = [tr("Ticket {number}: {title}", number=ticket["number"], title=ticket["title"]),
             tr("Status: {status}", status=STATUS[ticket["status"]]() if ticket["status"] in STATUS else ticket["status_label"])]
    if ticket["organization"]:
        lines.append(tr("Organisation: {name}", name=ticket["organization"]))
    if ticket["contact"]:
        lines.append(tr("Ansprechpartner: {name}", name=ticket["contact"]))
    if ticket["description"].strip():
        lines += ["", tr("Beschreibung:"), ticket["description"].strip()]
    if ticket["comments"]:
        lines += ["", tr("Verlauf (älteste zuerst):")]
        for comment in ticket["comments"]:
            lines += [f"[{_when(comment['created_at'])}] {_who(comment)}:", comment["body"].strip(), ""]
    return "\n".join(lines).strip()


def build_for_team(ticket: dict, *, internal: bool) -> Context:
    """Der Kontext aus einem Ticket (`team_ticket`) - fuer den Knopf und fuer die Entwuerfe der Aufgabe (`drafts.py`)."""
    task = tr("Schreibe eine Antwort an den Kunden auf dieses Ticket, als Mitglied des Teams.")
    if internal:
        task += " " + tr("Interne Notizen sind nur Hintergrund für dich - zitiere sie nicht und verrate sie nicht.")
    return Context(title=f"{ticket['number']} {ticket['title']}".strip(), task=task, text=text_of(ticket))


def build(user, object_id: str, field: str, options: dict) -> Context | None:
    """
    Für das Team mit Zugang zu den Tickets und nur für ein Ticket, das das Konto sieht (Unternehmen,
    wie `/api/db`) - sonst gibt es das Ticket hier nicht (404).
    """
    if not is_allowed(user, "tickets"):
        return None
    internal = bool(options.get("internal"))
    ticket = team_ticket(object_id, user=user, internal=internal)
    if ticket is None:
        return None
    return build_for_team(ticket, internal=internal)
