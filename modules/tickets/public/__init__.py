"""
Die öffentliche Schnittstelle der Tickets für Python - und **nur** das (Ticket 0.2).

Für das Kunden-Portal: alles hier nimmt die Organisation des Kunden mit und gibt nur heraus,
was zu ihr gehört und was ein Kunde lesen darf. Die Prüfung steht hier und nicht beim
Aufrufer, damit sie nicht vergessen werden kann. Wer hier importiert, braucht `tickets` in
`depends_on` seiner `module.json`.

Ein Ticket kommt als `dict` heraus, nie als Modell: was ein Kunde nicht sehen soll
(Zuteilung, Priorität, interne Notizen, wer im Team was geändert hat), steht gar nicht darin.
"""

import re

from django.core.exceptions import ValidationError
from django.db.models import Case, IntegerField, Max, Q, Value, When

from modules.tickets.backend.api import add_comment, visible_tickets
from django.db import transaction

from core.backend.database.actor import acting_as

from modules.tickets.backend.events import attachment_created, customer_tickets_requested, ticket_event_created
from modules.tickets.backend.models import Ticket, TicketAttachment, TicketEvent
from modules.tickets.backend.parents import Placement, register_ticket_parent
from modules.tickets.backend.renumber import move_under as move_ticket_under, replace_parent_prefix as replace_ticket_prefix
from modules.tickets.backend.sources import importing, in_session, written_in_session
from modules.tickets.backend.merge import merged_into, ticket_merge_check, ticket_merged
from modules.tickets.backend.language import ticket_language
from modules.tickets.backend.split import ticket_split
from core.backend.i18n import tr

__all__ = [
    "TicketNotFound", "add_customer_reply", "cancel_customer_ticket", "create_customer_ticket", "customer_ticket",
    "customer_tickets", "resolve_customer_ticket",
    "customer_tickets_requested", "ticket_event_created", "ticket_summary",
    # Fuer Erweiterungen, die Tickets aus einem anderen System spiegeln (Ticket 0.3):
    # Anhänge im Portal (Ticket 0.4):
    "AttachmentError", "add_customer_attachments", "serve_customer_attachment", "ATTACHMENT_REQUEST_BYTES",
    "MAX_ATTACHMENT_BYTES",
    # Eigene Daten mitnehmen (Kunden-Portal 1.0): die Dateien, die ein Kunde selbst hochgeladen hat.
    "customer_uploads", "customer_search", "customer_upload_bytes",
    # Anhänge spiegeln (Ticket 0.4):
    "attachment_created", "attachment_for_export", "add_external_attachment", "known_attachments",
    "set_attachment_external",
    "STATUSES", "add_external_comment", "event_for_export", "external_tickets", "importing", "set_event_external", "set_ticket_external",
    "ticket_external", "upsert_external_ticket",
    # Nummern Stufe 3 (CRM 0.7): wer neue Tickets einem Projekt zuordnet (`projekte.tickets`), meldet
    # sich mit `register_ticket_parent` an und gibt `Placement` zurueck; eine neue Projektnummer
    # schreibt `replace_ticket_prefix` um, das einmalige Umstellen nutzt `ticket_numbering` und
    # `move_ticket_under`.
    "Placement", "register_ticket_parent", "replace_ticket_prefix", "move_ticket_under", "ticket_numbering",
    # Übernahme aus NocoDB (Stufe 4, eigene Erweiterung `tickets.nocodb`): das Modell, um Tickets mit
    # ihrer Nummer anzulegen (`number`, `project_id`, `external_source`/`external_id`).
    "Ticket",
    # Fuer Erweiterungen, die ein Ticket fuer das Team zusammenfassen (die KI, `tickets.ki`):
    "team_ticket",
    # Fuer Erweiterungen, die nur aus der Oberflaeche etwas nach aussen schicken (`tickets.mail`):
    # entstand der Eintrag in einer Sitzung - nicht per Schluessel oder MCP?
    "written_in_session", "in_session",
    # Zusammenfuehren (Ticket 0.6): Erweiterungen ziehen ihre Daten mit (`ticket_merged`), melden, was
    # nicht mitkann (`ticket_merge_check`), und finden das Ziel einer alten Herkunft (`merged_into`).
    "ticket_merged", "ticket_merge_check", "merged_into",
    # Ticket 0.7: Aufteilen (`ticket_split`: Erweiterungen ziehen mit, was an den Kommentaren haengt) und
    # die Sprache, in der das Team dem Kunden schreibt (`ticket_language`: Kontakt, sonst Portal-Zugang).
    "ticket_split", "ticket_language",
]

#: Die Status eines Tickets - Wert und Name.
STATUSES = tuple(Ticket.STATUSES)

MAX_TITLE = 300
MAX_TEXT = 20_000


class TicketNotFound(LookupError):
    """Kein Ticket dieser Organisation mit dieser id - auch wenn es eines anderer gibt."""


def _ticket_out(ticket: Ticket) -> dict:
    return {
        "id": str(ticket.id), "number": ticket.display_id, "title": ticket.title,
        "description": ticket.description, "status": ticket.status,
        "created_at": ticket.created_at.isoformat(), "updated_at": ticket.updated_at.isoformat(),
        "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
    }


def _author(event: TicketEvent) -> str:
    """Der Kunde sieht Vornamen des Teams, keine Anmeldenamen."""
    if event.user is None:
        return event.author_name
    if event.from_customer:
        return event.user.get_full_name() or event.user.get_username()
    return event.user.first_name


def _attachment_out(attachment: TicketAttachment) -> dict:
    """Wie der Kunde einen Anhang sieht - die Adresse liefert das Portal (`/api/portal/attachments/…`)."""
    return {"id": str(attachment.id), "name": attachment.name, "size": attachment.size,
            "content_type": attachment.content_type, "url": f"/api/portal/attachments/{attachment.id}"}


def _event_out(event: TicketEvent) -> dict:
    return {
        "id": str(event.id), "kind": event.kind, "created_at": event.created_at.isoformat(),
        "body": event.body if event.kind == TicketEvent.COMMENT else "",
        "status_from": event.status_from, "status_to": event.status_to,
        "from_customer": event.from_customer, "author": _author(event),
        # Nur an Einträgen, die der Kunde sieht - an einer internen Notiz kommt `_event_out` gar nicht an.
        "attachments": [_attachment_out(a) for a in event.attachments.all()],
    }


def _of(organization_id, company_id=None) -> "Ticket.objects":
    """
    Die Tickets der Organisation - mit `company_id` (das Unternehmen des Portal-Zugangs, Core 1.3.5
    Stufe 4) nur die dieses Unternehmens: bei gemeinsamer Kundenkartei hat eine Organisation Tickets
    bei mehreren, und ein Zugang sieht nur die seines Unternehmens.
    """
    if not organization_id:
        raise TicketNotFound("Keine Organisation.")
    query = Ticket.objects.filter(organization_id=organization_id)
    return query.filter(company_id=company_id) if company_id else query


#: Was fuer den Kunden neu ist: ein Eintrag, den er sieht, und den nicht er selbst geschrieben hat -
#: eine Antwort des Teams, ein Statuswechsel, ein Ticket, das das Team fuer ihn angelegt hat.
TEAM_ACTIVITY = Q(events__from_customer=False) & (
    Q(events__kind__in=(TicketEvent.CREATED, TicketEvent.STATUS_CHANGE, TicketEvent.CANCELLED))
    | Q(events__kind=TicketEvent.COMMENT, events__public=True)
)


#: Höchstens so lang ist ein Suchbegriff im Portal.
MAX_QUERY = 100


def customer_search(query: str) -> Q:
    """
    Wonach ein Kunde in seinen Anliegen sucht (Kunden-Portal 1.0): Betreff, Beschreibung, Nummer und
    der Text der Antworten, die er sieht - nie interne Notizen. Jedes Wort muss vorkommen.
    """
    found = Q()
    for word in (query or "").strip()[:MAX_QUERY].split():
        public_reply = Ticket.objects.filter(events__kind=TicketEvent.COMMENT, events__public=True,
                                             events__body__icontains=word).values("pk")
        found &= (Q(title__icontains=word) | Q(description__icontains=word) | Q(display_id__icontains=word)
                  | Q(pk__in=public_reply))
    return found


def customer_tickets(organization_id, company_id=None, *, query: str = "", state: str = "") -> list[dict]:
    """
    Die Tickets der Organisation, offene zuerst, dann nach letzter Bewegung. `team_activity_at`:
    wann das Team zuletzt etwas getan hat, das der Kunde sieht - daraus macht das Portal „neu“.
    `query` sucht (`customer_search`), `state` ist `open` (alles außer erledigt) oder `done`.
    """
    done_last = Case(When(status=Ticket.DONE, then=Value(1)), default=Value(0), output_field=IntegerField())
    query_set = _of(organization_id, company_id)
    if query.strip():
        query_set = query_set.filter(customer_search(query))
    if state == "open":
        query_set = query_set.exclude(status=Ticket.DONE)
    elif state == "done":
        query_set = query_set.filter(status=Ticket.DONE)
    query = query_set.annotate(team_activity=Max("events__created_at", filter=TEAM_ACTIVITY))
    # Erweiterungen duerfen vorher frisch abgleichen (etwa aus Nextcloud Deck); scheitert das, bleibt der Stand.
    customer_tickets_requested.send(sender=Ticket, organization_id=str(organization_id))
    return [{**_ticket_out(t), "team_activity_at": t.team_activity.isoformat() if t.team_activity else None}
            for t in query.order_by(done_last, "-updated_at")]


def _find(organization_id, ticket_id, company_id=None) -> Ticket:
    try:
        ticket = _of(organization_id, company_id).filter(pk=ticket_id).first()
    except (ValueError, ValidationError):  # keine UUID
        ticket = None
    if ticket is None:
        raise TicketNotFound("Dieses Ticket gibt es nicht.")
    return ticket


def customer_ticket(organization_id, ticket_id, company_id=None) -> dict:
    """Ein Ticket mit dem Verlauf, den der Kunde lesen darf."""
    ticket = _find(organization_id, ticket_id, company_id)
    events = [e for e in ticket.events.select_related("user").prefetch_related("attachments") if e.visible_to_customer]
    return {**_ticket_out(ticket), "history": [_event_out(e) for e in events]}


def create_customer_ticket(organization_id, user, title: str, description: str, *, parent: str = "",
                           company_id=None) -> dict:
    """
    Ein Anliegen eines Kunden. `parent`: was vor `T{n}` steht, wenn es nicht die Organisation ist -
    etwa das Projekt, das der Kunde gewählt hat (`O3305PR1`). Es muss mit der Kennung der
    Organisation beginnen, sonst gilt die Organisation. `company_id`: das Unternehmen des Zugangs -
    ihm gehoert das Anliegen (ohne: das der Organisation).
    """
    title = (title or "").strip()[:MAX_TITLE]
    if not title:
        raise ValueError(tr("Bitte einen Betreff angeben."))
    _of(organization_id)
    ticket = Ticket(
        user=user, organization_id=organization_id, title=title, description=(description or "").strip()[:MAX_TEXT],
    )
    if company_id:
        ticket.company_id = company_id
    organization = ticket._organization_prefix()
    # Mit oder ohne Kurzzeichen des Unternehmens davor (Stufe 6) - ein Projekt von vorher hat keines.
    plain = re.sub(r"^[A-Z0-9]{2,6}-", "", organization)
    if parent and plain and (parent.startswith(organization) or re.sub(r"^[A-Z0-9]{2,6}-", "", parent).startswith(plain)):
        ticket.parent_hint = parent
    ticket.save()
    return _ticket_out(ticket)


def add_customer_reply(organization_id, ticket_id, user, body: str, company_id=None) -> dict:
    """Eine Antwort des Kunden - immer öffentlich. Ein erledigtes Ticket öffnet sie wieder."""
    ticket = _find(organization_id, ticket_id, company_id)
    event = add_comment(ticket, user, body, public=True)
    if ticket.status in (Ticket.DONE, Ticket.WAITING):
        ticket.status = Ticket.OPEN
        ticket.save()
    return _event_out(event)


def resolve_customer_ticket(organization_id, ticket_id, user, company_id=None) -> dict:
    """Der Kunde markiert sein Anliegen als erledigt - der Statuswechsel steht in seinem Namen im Verlauf."""
    ticket = _find(organization_id, ticket_id, company_id)
    if ticket.status != Ticket.DONE:
        with acting_as(user):
            ticket.status = Ticket.DONE
            ticket.save()
    return _ticket_out(ticket)


def cancel_customer_ticket(organization_id, ticket_id, user, company_id=None) -> dict:
    """Der Kunde zieht sein Anliegen zurueck: ein Eintrag „storniert“, dann erledigt."""
    ticket = _find(organization_id, ticket_id, company_id)
    if ticket.status == Ticket.DONE:
        raise ValueError(tr("Ein erledigtes Anliegen lässt sich nicht mehr stornieren."))
    with transaction.atomic(), acting_as(user):
        TicketEvent.objects.create(ticket=ticket, user=user, kind=TicketEvent.CANCELLED, public=True, from_customer=True)
        ticket.status = Ticket.DONE
        ticket.save()
    return _ticket_out(ticket)


def team_ticket(ticket_id, *, user=None, internal: bool = False, comments: int = 30) -> dict | None:
    """
    Ein Ticket, wie das Team es liest - `None`, wenn es keines mit dieser id gibt. Ob das Konto
    die Tickets sehen darf, prueft der Aufrufer (`is_allowed`), wie die Seite des Teams.

    Mit `user` (jede Anfrage eines Kontos): nur ein Ticket, das dieses Konto sieht - die
    Unternehmen wie `/api/db` (Core 1.3.5, Stufe 3); sonst `None`. Ohne `user` nur fuer Aufgaben
    im Hintergrund, die kein Konto haben.

    Im Verlauf stehen nur Kommentare, die letzten `comments`, aelteste zuerst: Antworten an den
    Kunden und von ihm; **interne Notizen nur mit `internal=True`**. Statt Anmeldenamen der Vorname
    (Team) bzw. der Name (Kunde), wie im Portal.
    """
    try:
        tickets = Ticket.objects if user is None else visible_tickets(user)
        ticket = tickets.select_related("organization", "contact").filter(pk=ticket_id).first()
    except (ValueError, ValidationError):  # keine UUID
        ticket = None
    if ticket is None:
        return None
    events = ticket.events.select_related("user").filter(kind=TicketEvent.COMMENT).exclude(body="")
    if not internal:
        events = events.filter(public=True)
    latest = list(events.order_by("-created_at")[:comments])[::-1]
    contact = ticket.contact
    return {
        "id": str(ticket.id), "number": ticket.display_id, "title": ticket.title,
        "description": ticket.description, "status": ticket.status,
        "status_label": dict(Ticket.STATUSES).get(ticket.status, ticket.status),
        "organization": ticket.organization.name if ticket.organization_id else "",
        "contact": " ".join(p for p in (contact.first_name, contact.last_name) if p) if contact else "",
        "created_at": ticket.created_at.isoformat(),
        "comments": [{"created_at": e.created_at.isoformat(), "author": _author(e), "from_customer": e.from_customer,
                      "public": e.public, "body": e.body} for e in latest],
    }


def ticket_numbering() -> list[dict]:
    """Alle Tickets in der Reihenfolge ihres Anlegens: `{"id", "organization_id", "company_id", "parent", "display_id"}`."""
    return [
        {"id": str(pk), "organization_id": str(org) if org else None, "company_id": str(company),
         "parent": parent, "display_id": display}
        for pk, org, company, parent, display in Ticket.objects.order_by("created_at", "number", "pk")
        .values_list("pk", "organization_id", "company_id", "parent", "display_id")
    ]


def ticket_summary(ticket) -> dict:
    """Was eine Benachrichtigung über ein Ticket braucht - für Empfänger von `ticket_event_created`."""
    return {
        "id": str(ticket.id), "number": ticket.display_id, "title": ticket.title, "status": ticket.status,
        "organization_id": str(ticket.organization_id) if ticket.organization_id else None,
        "assigned_to_id": ticket.assigned_to_id, "company_id": str(ticket.company_id),
    }


# --- Fuer Erweiterungen, die Tickets aus einem anderen System spiegeln (Ticket 0.3) ---------


def external_tickets(source: str, company_id=None, prefix: str | None = None) -> dict[str, dict]:
    """
    `{external_id: {"id", "status", "organization_id"}}` - was schon gespiegelt ist.

    `company_id` (Core 1.3.5, Stufe 6): nur die Tickets dieses Unternehmens - eine Erweiterung mit
    einer Konfiguration je Unternehmen sieht nur ihre. `prefix`: nur Kennungen, die so beginnen, und
    der Schluessel ohne ihn (fuer Kennungen mit dem Vorsatz ihrer Konfiguration, etwa `"2:"`).
    """
    rows = Ticket.objects.filter(external_source=source).exclude(external_id="")
    if company_id is not None:
        rows = rows.filter(company_id=company_id)
    if prefix:
        rows = rows.filter(external_id__startswith=prefix)
    cut = len(prefix or "")
    return {
        row["external_id"][cut:]: {"id": str(row["id"]), "status": row["status"],
                                   "organization_id": str(row["organization_id"]) if row["organization_id"] else None}
        for row in rows.values("id", "external_id", "status", "organization_id")
        if row["external_id"][cut:]
    }


def upsert_external_ticket(source: str, external_id: str, *, organization_id, title: str, description: str,
                           status: str, company_id=None, author_name: str = "", category: str = "") -> dict:
    """
    Ein Ticket aus einem anderen System anlegen oder angleichen. Laeuft unter `importing(source)`:
    der Verlauf traegt die Herkunft, und die Erweiterung schickt ihn nicht zurueck.
    Rueckgabe: `{"id", "created", "changed", "skipped"}`.

    `company_id` (Core 1.3.5, Stufe 3): in welches Unternehmen ein **neues** Ticket kommt - ohne das
    seiner Organisation. Ein bestehendes wechselt sein Unternehmen nicht. Gehoert das bestehende
    einem **anderen** Unternehmen als `company_id`, bleibt es unberuehrt (Stufe 6): Rueckgabe
    `{"id": None, "created": False, "changed": False, "skipped": True}` - der Aufrufer zaehlt es.

    `author_name`: wer drueben anlegte (etwa der Absender einer Mail) - steht im Verlauf am Eintrag
    „angelegt“ statt „Jemand“. `category`: die Kategorie eines **neuen** Tickets (Ticket 0.6) - danach
    weisen die Regeln des Unternehmens es zu; eine unbekannte faellt weg.

    Wurde das Ticket mit dieser Herkunft zusammengefuehrt (Ticket 0.6), gilt das Ziel - es wird nicht
    neu angelegt und nicht angeglichen: `{"id": Ziel, "created": False, "changed": False, "skipped": False}`.
    """
    if status not in dict(Ticket.STATUSES):
        raise ValueError(tr("Unbekannter Status {status}.", status=repr(status)))
    values = {"organization_id": organization_id, "title": (title or "").strip()[:MAX_TITLE] or "Ohne Titel",
              "description": (description or "")[:MAX_TEXT], "status": status}
    with transaction.atomic(), importing(source):
        ticket = Ticket.objects.filter(external_source=source, external_id=str(external_id)).first()
        if ticket is None and Ticket.all_objects.filter(external_source=source, external_id=str(external_id)).exists():
            # Hier in den Papierkorb gelegt (Core 1.3.8): nicht neu anlegen und nicht angleichen - die Kennung
            # bleibt vergeben, bis das Ticket zurueckkommt oder endgueltig geht.
            return {"id": None, "created": False, "changed": False, "skipped": True}
        if ticket is None:
            target = merged_into(source, external_id)
            if target is not None:
                if company_id and str(target.company_id) != str(company_id):
                    return {"id": None, "created": False, "changed": False, "skipped": True}
                return {"id": str(target.pk), "created": False, "changed": False, "skipped": False}
            ticket = Ticket(external_source=source, external_id=str(external_id), company_id=company_id or None,
                            **values)
            if category:
                from modules.crm.public import organization_company
                from modules.tickets.backend.routing import settings_for

                company = company_id or ticket.company_id or (
                    organization_company(organization_id) if organization_id else None)
                known = {c.get("key") for c in settings_for(company).categories or []}
                ticket.category = category if category in known else ""
            ticket.save()
            if author_name:
                TicketEvent.objects.filter(ticket=ticket, kind=TicketEvent.CREATED, user__isnull=True).update(
                    author_name=author_name[:150])
            return {"id": str(ticket.id), "created": True, "changed": True, "skipped": False}
        if company_id and str(ticket.company_id) != str(company_id):
            # Nie in ein falsches Unternehmen schreiben - auch nicht Titel oder Status.
            return {"id": None, "created": False, "changed": False, "skipped": True}
        changed = [k for k, v in values.items() if str(getattr(ticket, k) or "") != str(v or "")]
        if changed:
            for key in changed:
                setattr(ticket, key, values[key])
            ticket.save()
        return {"id": str(ticket.id), "created": False, "changed": bool(changed), "skipped": False}


def add_external_comment(ticket_id, source: str, external_id: str, *, body: str, author_name: str = "",
                         from_customer: bool = False, created_at=None) -> bool:
    """Einen Kommentar von drueben einspielen - oeffentlich, einmal je `external_id`. `True`, wenn neu."""
    if TicketEvent.objects.filter(ticket_id=ticket_id, source=source, external_id=str(external_id)).exists():
        return False
    if TicketEvent.objects.filter(ticket_id=ticket_id, external_id=str(external_id)).exclude(source=source).exists():
        return False  # hier geschrieben und hinuebergeschickt - schon da
    with importing(source):
        event = TicketEvent.objects.create(
            ticket_id=ticket_id, kind=TicketEvent.COMMENT, body=(body or "")[:20_000], public=True,
            from_customer=from_customer, source=source, external_id=str(external_id), author_name=author_name[:150],
        )
    if created_at is not None:
        TicketEvent.objects.filter(pk=event.pk).update(created_at=created_at)
    return True


def set_ticket_external(ticket_id, source: str, external_id: str) -> None:
    """Nach dem Hinueberschicken: welche Karte (o. ae.) zu diesem Ticket gehoert."""
    Ticket.objects.filter(pk=ticket_id).update(external_source=source, external_id=str(external_id))


def set_event_external(event_id, external_id: str) -> None:
    """Nach dem Hinueberschicken eines Kommentars: seine Id drueben - der naechste Abgleich kennt ihn dann."""
    TicketEvent.objects.filter(pk=event_id).update(external_id=str(external_id))


def ticket_external(ticket_id) -> dict | None:
    """Das Ticket in der Form, die eine Erweiterung zum Hinueberschicken braucht."""
    ticket = Ticket.objects.filter(pk=ticket_id).select_related("organization", "user").first()
    if ticket is None:
        return None
    return {
        "id": str(ticket.id), "number": ticket.display_id, "title": ticket.title, "description": ticket.description,
        "status": ticket.status, "organization_id": str(ticket.organization_id) if ticket.organization_id else None,
        "organization_name": ticket.organization.name if ticket.organization_id else "",
        "external_source": ticket.external_source, "external_id": ticket.external_id,
        "company_id": str(ticket.company_id),
        # Wer es angelegt hat - etwa der Kunde im Portal; leer, wenn das Konto weg ist.
        "user_email": ticket.user.email if ticket.user_id else "",
        "user_name": (ticket.user.get_full_name() or ticket.user.get_username()) if ticket.user_id else "",
    }


def event_for_export(event_id) -> dict | None:
    """Ein Verlaufseintrag zum Hinueberschicken - mit dem Namen, den auch der Kunde saehe."""
    event = TicketEvent.objects.filter(pk=event_id).select_related("user").first()
    if event is None:
        return None
    author = (event.user.get_full_name() or event.user.get_username()) if event.user else event.author_name
    return {"id": str(event.id), "kind": event.kind, "body": event.body, "public": event.public,
            "from_customer": event.from_customer, "author": author, "author_email": event.user.email if event.user else "",
            "external_id": event.external_id, "source": event.source}


# --- Anhänge im Portal (Ticket 0.4) ----------------------------------------------------

from modules.tickets.backend.attachments import AttachmentError, serve, store  # noqa: E402
from modules.tickets.backend.attachments import MAX_REQUEST_BYTES as ATTACHMENT_REQUEST_BYTES  # noqa: E402
from modules.tickets.backend.attachments import MAX_BYTES as MAX_ATTACHMENT_BYTES  # noqa: E402


def add_customer_attachments(organization_id, ticket_id, user, files, event_id=None, company_id=None) -> list[dict]:
    """
    Dateien des Kunden an sein Anliegen - an seine eigene Antwort (`event_id`) oder, ohne, an das
    Anlegen. Eine Antwort des Teams oder eine interne Notiz nimmt keine Dateien des Kunden.
    """
    ticket = _find(organization_id, ticket_id, company_id)
    if event_id:
        event = ticket.events.filter(pk=event_id, kind=TicketEvent.COMMENT, from_customer=True, user=user).first()
    else:
        event = ticket.events.filter(kind=TicketEvent.CREATED).first()
    if event is None:
        raise TicketNotFound("Diesen Eintrag gibt es nicht.")
    with transaction.atomic():
        stored = [store(ticket, event, upload, user) for upload in files]
    return [_attachment_out(a) for a in stored]


def customer_uploads(organization_id, user, company_id=None) -> list[dict]:
    """
    Die Dateien, die dieses Konto selbst an Anliegen der Organisation gehängt hat (Kunden-Portal 1.0,
    „eigene Daten mitnehmen“) - mit `read()` für den Inhalt. Nur eigene, nur an Einträgen, die der
    Kunde sieht.
    """
    if not organization_id:
        return []
    # Ueber `_of`: nur Anliegen, die der Kunde sieht - keines im Papierkorb (Ticket 1.0).
    found = TicketAttachment.objects.select_related("event", "ticket").filter(
        ticket__in=_of(organization_id, company_id), user=user)
    out = []
    for attachment in found.order_by("created_at"):
        if not attachment.visible_to_customer:
            continue

        def read(item=attachment) -> bytes:
            with item.file.open("rb") as handle:
                return handle.read()

        out.append({"id": str(attachment.id), "ticket_id": str(attachment.ticket_id),
                    "ticket_number": attachment.ticket.display_id, "name": attachment.name,
                    "size": attachment.size, "read": read})
    return out


def customer_upload_bytes(user, since) -> int:
    """Wie viele Bytes dieses Konto seit `since` an Tickets gehaengt hat - fuer eine Grenze je Tag (Ticket 1.0)."""
    from django.db.models import Sum

    # `_base_manager`: auch an Tickets im Papierkorb - Loeschen setzt die Grenze nicht zurueck.
    found = TicketAttachment._base_manager.filter(user=user, created_at__gte=since)
    return found.aggregate(n=Sum("size"))["n"] or 0


def serve_customer_attachment(organization_id, attachment_id, *, download: bool = False, allow=None, company_id=None):
    """
    Die Datei, wenn sie an einem Anliegen der Organisation hängt und der Kunde ihren Eintrag sieht.
    `allow(ticket_id)`: sieht dieser Zugang das Anliegen (Rechte im Kunden-Portal 0.5)? Sonst wie unbekannt.
    """
    try:
        # Ueber `_of`: nur an Anliegen, die der Kunde sieht - keines im Papierkorb (Ticket 1.0).
        attachment = TicketAttachment.objects.select_related("event").filter(
            pk=attachment_id, ticket__in=_of(organization_id, company_id)).first()
    except (ValueError, ValidationError, TicketNotFound):
        attachment = None
    if attachment is None or not organization_id or not attachment.visible_to_customer:
        raise TicketNotFound("Diesen Anhang gibt es nicht.")
    if allow is not None and not allow(str(attachment.ticket_id)):
        raise TicketNotFound("Diesen Anhang gibt es nicht.")
    return serve(attachment, download=download)


# --- Anhänge spiegeln (Ticket 0.4) ------------------------------------------------------


def attachment_for_export(attachment_id) -> dict | None:
    """Ein Anhang zum Hinüberschicken - mit Inhalt (höchstens 20 MB) und dem Eintrag, an dem er hängt."""
    attachment = TicketAttachment.objects.select_related("event").filter(pk=attachment_id).first()
    if attachment is None:
        return None
    with attachment.file.open("rb") as handle:
        content = handle.read()
    return {"id": str(attachment.id), "ticket_id": str(attachment.ticket_id), "name": attachment.name,
            "content_type": attachment.content_type, "content": content, "external_id": attachment.external_id,
            "event_kind": attachment.event.kind, "event_external_id": attachment.event.external_id}


def set_attachment_external(attachment_id, external_id: str) -> None:
    """Nach dem Hinüberschicken: die Kennung drüben - der nächste Abgleich holt ihn nicht zurück."""
    TicketAttachment.objects.filter(pk=attachment_id).update(external_id=str(external_id)[:140])


def add_external_attachment(ticket_id, source: str, external_id: str, *, name: str, content: bytes,
                            event_external_id: str = "") -> bool:
    """
    Eine Datei von drüben an den Eintrag mit `event_external_id` (ohne: an das Anlegen). Einmal je
    `external_id` - auch wenn sie von hier stammt. `True`, wenn neu. Eine Datei, die hier nicht geht
    (leer, zu groß, zu viele am Eintrag), bleibt drüben - `False`, der Abgleich läuft weiter (Ticket 1.0).
    """
    if TicketAttachment.objects.filter(ticket_id=ticket_id, external_id=str(external_id)).exists():
        return False
    ticket = Ticket.objects.filter(pk=ticket_id).first()
    if ticket is None:
        return False
    events = ticket.events.all()
    event = (events.filter(external_id=str(event_external_id)).first() if event_external_id
             else events.filter(kind=TicketEvent.CREATED).first())
    if event is None:
        return False
    from django.core.files.base import ContentFile

    upload = ContentFile(content, name=name or "datei")
    try:
        with importing(source), transaction.atomic():
            store(ticket, event, upload, None, source=source, external_id=str(external_id)[:140])
    except AttachmentError as error:
        import logging

        logging.getLogger(__name__).warning("Anhang %s aus %s nicht übernommen: %s", external_id, source, error)
        return False
    return True


def known_attachments(ticket_id) -> set[str]:
    """Die Kennungen drüben, die dieses Ticket schon als Anhang hat - geholt oder hinübergeschickt."""
    return set(TicketAttachment.objects.filter(ticket_id=ticket_id).exclude(external_id="")
               .values_list("external_id", flat=True))

