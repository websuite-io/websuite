"""
Textbausteine (Ticket 0.6): Vorlagen fuer Antworten mit Platzhaltern.

Ein Baustein hat einen Namen, ein Kuerzel (zum Finden mit „/“ im Antwortfeld) und einen Text. Er
gilt fuer alle oder je Unternehmen (`TicketTemplates`, `CompanySettings`); ein Ticket nimmt die
Bausteine seines Unternehmens, ohne eigene die gemeinsamen.

**Platzhalter** wie in den Automationen: `{name}` in geschweiften Klammern, ersetzt in einem Durchgang
per Regex (`PLACEHOLDER`) - ein eingesetzter Wert wird nicht noch einmal gelesen, ein unbekannter
Platzhalter bleibt stehen. Eingesetzt wird am Server aus dem Ticket, das das Konto sieht; Deutsch und
Englisch gehen beide (`{vorname}` = `{first_name}`).

**Persoenlich** (Ticket 0.7): jedes Konto hat dazu eigene Bausteine (`TicketPersonalTemplates`), die nur
es sieht; im Antwortfeld stehen sie neben denen des Unternehmens.

**Je Sprache** (Ticket 0.7): ein Baustein kann einen englischen Text haben (`body_en`). Spricht der
Kontakt des Tickets Englisch (`language.ticket_language`), setzt das Antwortfeld diesen ein.

Name und Kuerzel sind nur fuer das Team - im Portal und in der Mail steht nur der eingesetzte Text,
und den schickt erst ab, wer ihn ins Feld uebernimmt.
"""

import re
import uuid

from core.backend.i18n import tr

PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
SHORTCUT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,29}$")
MAX_ITEMS = 200
MAX_BODY = 5000

#: Platzhalter -> Feld (Deutsch und Englisch).
NAMES = {
    "name": "name", "vorname": "first_name", "first_name": "first_name", "nachname": "last_name",
    "last_name": "last_name", "organisation": "organization", "organization": "organization",
    "nummer": "number", "number": "number", "ticket": "number", "titel": "title", "title": "title",
    "bearbeiter": "agent", "agent": "agent", "bearbeiter_vorname": "agent_first_name",
    "agent_first_name": "agent_first_name",
}


def clean(raw) -> list[dict]:
    if not isinstance(raw, list) or len(raw) > MAX_ITEMS:
        raise ValueError(tr("Textbausteine als Liste, höchstens {n}.", n=MAX_ITEMS))
    items, shortcuts = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError(tr("Die Textbausteine sind falsch angegeben."))
        name = " ".join(str(item.get("name") or "").split())[:80]
        shortcut = str(item.get("shortcut") or "").strip().lower()
        body = str(item.get("body") or "").replace("\r\n", "\n").strip()
        body_en = str(item.get("body_en") or "").replace("\r\n", "\n").strip()
        if not name or not body:
            raise ValueError(tr("Jeder Textbaustein braucht einen Namen und einen Text."))
        if len(body) > MAX_BODY or len(body_en) > MAX_BODY:
            raise ValueError(tr("Ein Textbaustein hat höchstens {n} Zeichen.", n=MAX_BODY))
        if shortcut and (not SHORTCUT.match(shortcut) or shortcut in shortcuts):
            raise ValueError(tr("Ein Kürzel ist kurz (a-z, 0-9) und kommt nur einmal vor."))
        shortcuts.add(shortcut)
        try:
            ident = str(uuid.UUID(str(item.get("id"))))
        except (ValueError, TypeError):
            ident = str(uuid.uuid4())
        items.append({"id": ident, "name": name, "shortcut": shortcut, "body": body, "body_en": body_en})
    return items


def values_for(ticket, user) -> dict:
    contact = ticket.contact if ticket.contact_id else None
    first = contact.first_name if contact else ""
    last = contact.last_name if contact else ""
    organization = ticket.organization.name if ticket.organization_id else ""
    return {
        "first_name": first, "last_name": last,
        "name": " ".join(p for p in (first, last) if p) or organization,
        "organization": organization, "number": ticket.display_id, "title": ticket.title,
        "agent": (f"{user.first_name} {user.last_name}".strip() or user.get_username()),
        "agent_first_name": user.first_name or user.get_username(),
    }


def render(body: str, values: dict) -> str:
    def replace(match):
        field = NAMES.get(match.group(1))
        return str(values.get(field, "")) if field else match.group(0)

    return PLACEHOLDER.sub(replace, body or "")


def personal(user) -> list[dict]:
    from .models import TicketPersonalTemplates

    row = TicketPersonalTemplates.objects.filter(user_id=getattr(user, "pk", None)).first()
    return list(row.items or []) if row else []


def save_personal(user, raw) -> list[dict]:
    from .models import TicketPersonalTemplates

    items = clean(raw)
    TicketPersonalTemplates.objects.update_or_create(user=user, defaults={"items": items})
    return items


def for_ticket(ticket, user=None) -> list[dict]:
    """Die Bausteine des Unternehmens des Tickets, mit `user` dahinter seine eigenen (`personal`)."""
    from .models import TicketTemplates

    shared = [{**item, "personal": False} for item in TicketTemplates.effective(ticket.company_id).items or []]
    own = [{**item, "personal": True} for item in personal(user)] if user is not None else []
    # Ein eigenes Kuerzel, das das Unternehmen schon hat, verdeckt es nicht - das des Unternehmens gilt.
    taken = {item.get("shortcut") for item in shared if item.get("shortcut")}
    return shared + [{**item, "shortcut": "" if item.get("shortcut") in taken else item.get("shortcut", "")}
                     for item in own]


def text_for(item: dict, language: str) -> str:
    """Der Text in der Sprache des Kontakts - Englisch, wenn es ihn gibt, sonst der deutsche."""
    if language == "en" and (item.get("body_en") or "").strip():
        return item["body_en"]
    return item.get("body") or ""
