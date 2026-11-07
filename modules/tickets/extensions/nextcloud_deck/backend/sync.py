"""
Der Abgleich zwischen Deck und den Tickets.

**Deck → WebSuite** (`pull`): Karten des Boards mit dem Label einer Organisation werden Tickets
dieser Organisation; die Spalte sagt den Status (archiviert, als erledigt markiert oder vom Board
verschwunden: erledigt). Kommentare werden oeffentliche Eintraege im Verlauf - der Kunde liest sie.
Alles laeuft ueber `modules/tickets/public/`, mit `importing`: nichts davon geht zurueck.

**WebSuite → Deck** (`enqueue`, `flush`): was im Portal oder in der WebSuite entsteht - ein neues
Ticket, ein oeffentlicher Kommentar, ein Statuswechsel - kommt in die Warteschlange und geht nach
dem Speichern hinaus. Interne Notizen gehen nie nach Deck: dort sieht der Kunde jeden Kommentar.

**Anhaenge** (Deck 0.2): eine Datei an einem oeffentlichen Eintrag (neues Anliegen, Antwort an den
Kunden oder von ihm), die hier entstand, geht 1) in den Nextcloud-Ordner des Kunden
(`<Kundenordner>/<Unterordner>/<Ticketnummer> <Name>`, den Ordner fuehrt das CRM: `organization_folder`)
und 2) an die Karte; nimmt Deck sie nicht, ein Kommentar mit dem Link auf die Datei. Ohne Ordner nur
an die Karte. Das laeuft nie im Request (Dateien bis 20 MB, zweimal hinaus), sondern in der eigenen
Aufgabe `tickets.nextcloud_deck.attachments` - jede Minute, solange etwas wartet.

**Je Unternehmen** (Core 1.3.5, Stufe 6): jedes Unternehmen hat seine eigene Konfiguration (Verbindung,
Board, Labels). Der Lauf geht alle bereiten der Reihe nach durch; scheitert eine, laufen die anderen
weiter, und jede merkt sich ihren eigenen Fehler. Karten landen im Unternehmen ihrer Konfiguration,
und nur dessen Tickets gehen auf ihr Board.
"""

from __future__ import annotations

import logging
import re
from contextvars import ContextVar
from datetime import datetime

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from core.backend.platform import connections
from modules.crm.public import (
    external_value_of_organization, organization_by_external_value, organization_fits_company, organization_folder,
)
from modules.tickets.public import (
    add_external_comment,
    attachment_for_export,
    event_for_export,
    external_tickets,
    set_event_external,
    set_ticket_external,
    ticket_external,
    upsert_external_ticket,
)

from .deck import Deck, DeckError
from .models import SOURCE, CardRef, DeckSettings, LabelMapping, Outbox
from .webdav import Files, clean_folder, file_name
from core.backend.i18n import tr

log = logging.getLogger(__name__)

#: So steht eine Antwort des Kunden in Deck - wie bisher aus n8n („Kundenfeedback:“), mit Namen.
CUSTOMER_PREFIX = "Kundenfeedback ({name}):"
#: Erkannt wird beides: `Kundenfeedback (Name): …` und das alte `Kundenfeedback: …` aus n8n.
CUSTOMER_RE = re.compile(r"^Kundenfeedback(?: \((?P<name>[^)\n]{1,150})\))?:\s*", re.S)
#: Die Farbe neuer Kunden-Labels - wie in n8n.
LABEL_COLOR = "4b867c"
#: So beginnt der Kommentar, wenn Deck einen Anhang nicht nimmt. Der Abgleich holt ihn nicht zurueck -
#: der Link fuehrt in die Nextcloud des Teams, nicht ins Portal.
ATTACHMENT_PREFIX = "Anhang aus der WebSuite:"
#: Groesser nimmt die WebSuite selbst keine Anhaenge (`tickets/attachments.py`, `MAX_BYTES`).
MAX_ATTACHMENT = 20 * 1024 * 1024

STATUSES = ("open", "in_progress", "waiting", "done")

#: „Jetzt abgleichen“: der Lauf nimmt nur die Konfigurationen dieser Unternehmen (die das Konto sieht,
#: oder eines). Die Aufgabe laeuft im selben Thread (`schedules.run`), die Wahl reicht also hinein.
only_companies: ContextVar[set[str] | None] = ContextVar("tickets_nextcloud_deck_only", default=None)


def client(settings: DeckSettings) -> Deck:
    connection = connections.get(settings.connection_id, "nextcloud")
    if connection is None:
        raise DeckError(tr("Keine Verbindung zu Nextcloud gewählt."))
    return Deck.for_connection(connection)


def suggest_status(title: str) -> str:
    """Vorschlag nach dem Namen der Spalte."""
    name = title.lower()
    if any(w in name for w in ("erledigt", "fertig", "done", "geschlossen", "abgeschlossen", "closed")):
        return "done"
    if any(w in name for w in ("warte", "wait", "rückfrage", "rueckfrage", "kunde")):
        return "waiting"
    if any(w in name for w in ("arbeit", "progress", "bearbeitung", "doing", "läuft")):
        return "in_progress"
    return "open"


def suggest_organization(settings: DeckSettings, title: str) -> str | None:
    """Zu einem Label die Organisation: ueber das Feld aus NocoDB (`Organisations-URL`)."""
    return organization_by_external_value(settings.label_field, title)


def refresh_labels(deck: Deck, settings: DeckSettings) -> dict[int, LabelMapping]:
    """Die Labels des Boards nachtragen; Zuordnungen bleiben. Ein neues Label mit dem Slug eines
    Kunden wird ihm gleich zugeordnet."""
    labels = deck.labels(settings.board_id)
    seen = set()
    special = {settings.ticket_label_id, settings.cancelled_label_id}
    mine = LabelMapping.objects.filter(settings=settings)
    for label in labels:
        seen.add(label["id"])
        mapping, created = LabelMapping.objects.update_or_create(
            settings=settings, label_id=label["id"], defaults={"label_title": label["title"], "present": True})
        if created and label["id"] not in special:
            found = suggest_organization(settings, label["title"])
            if found:
                LabelMapping.objects.filter(pk=mapping.pk).update(organization_id=found)
    mine.exclude(label_id__in=seen).update(present=False)
    return {m.label_id: m for m in mine}


def _label_ids(card: dict) -> set:
    return {label.get("id") for label in card.get("labels") or [] if isinstance(label, dict)}


def status_of(card: dict, stack_id: int, settings: DeckSettings) -> str:
    if card.get("archived") or card.get("done"):
        return "done"
    if settings.cancelled_label_id and settings.cancelled_label_id in _label_ids(card):
        return "done"  # storniert
    return settings.stack_status.get(str(stack_id)) or "open"


def organization_of(card: dict, mappings: dict[int, LabelMapping]) -> str | None:
    for label in card.get("labels") or []:
        mapping = mappings.get(label.get("id")) if isinstance(label, dict) else None
        if mapping and mapping.organization_id:
            return str(mapping.organization_id)
    return None


def pull_comments(deck: Deck, card_id: int, ticket_id: str) -> int:
    added = 0
    for comment in deck.comments(card_id):
        message = str(comment.get("message") or "")
        if message.startswith(ATTACHMENT_PREFIX):
            continue  # unser Hinweis auf einen Anhang - der steht schon am Ticket
        match = CUSTOMER_RE.match(message)
        created = parse_datetime(str(comment.get("creationDateTime") or ""))
        if add_external_comment(
            ticket_id, SOURCE, str(comment.get("id")),
            body=message[match.end():] if match else message,
            author_name=(match.group("name") or "Kunde") if match else str(comment.get("actorDisplayName") or ""),
            from_customer=bool(match), created_at=created,
        ):
            added += 1
    return added


def known_cards(settings: DeckSettings) -> dict[str, dict]:
    """Die Tickets dieser Konfiguration nach Kartennummer - nur ihres Unternehmens, nur ihre Kennungen."""
    found = external_tickets(SOURCE, company_id=settings.company_pk(), prefix=settings.prefix)
    # Ohne Vorsatz (die erste Konfiguration): Kennungen mit „:“ gehoeren einer anderen.
    return {card: ticket for card, ticket in found.items() if ":" not in card}


def pull(deck: Deck, settings: DeckSettings) -> dict:
    mappings = refresh_labels(deck, settings)
    known = known_cards(settings)
    # Je Unternehmen (Core 1.3.5): neue Tickets landen im Unternehmen der Konfiguration.
    company = settings.company_pk()
    seen: set[str] = set()
    report = {"cards": 0, "created": 0, "updated": 0, "comments": 0, "closed": 0, "skipped": 0}
    for stack in deck.stacks(settings.board_id):
        for card in stack["cards"]:
            if settings.ticket_label_id and settings.ticket_label_id not in _label_ids(card):
                continue  # kein Kundenticket (ohne „Kundenfeedback“)
            organization = organization_of(card, mappings)
            if organization is None or not organization_fits_company(organization, company):
                continue  # ohne Organisation, oder eine eines anderen Unternehmens (getrennte Kartei)
            card_id = str(card["id"])
            seen.add(card_id)
            report["cards"] += 1
            result = upsert_external_ticket(
                SOURCE, settings.external_id(card_id), organization_id=organization, title=str(card.get("title") or ""),
                description=str(card.get("description") or ""), status=status_of(card, stack["id"], settings),
                company_id=company,
            )
            if result.get("skipped"):
                report["skipped"] += 1  # das Ticket gehoert einem anderen Unternehmen - bleibt, wie es ist
                continue
            report["created"] += result["created"]
            report["updated"] += result["changed"] and not result["created"]
            CardRef.objects.filter(settings=settings, card_id=card["id"]).exclude(ticket_id=result["id"]).delete()
            CardRef.objects.update_or_create(ticket_id=result["id"], defaults={
                "settings": settings, "card_id": card["id"], "stack_id": stack["id"]})
            report["comments"] += pull_comments(deck, card["id"], result["id"])
    # Vom Board verschwunden (archiviert oder geloescht): erledigt - nur Tickets dieser Konfiguration.
    for card_id, ticket in known.items():
        if card_id not in seen and ticket["status"] != "done":
            upsert_external_ticket(SOURCE, settings.external_id(card_id), organization_id=ticket["organization_id"],
                                   **_current(ticket["id"]), status="done", company_id=company)
            report["closed"] += 1
    return report


def _current(ticket_id: str) -> dict:
    data = ticket_external(ticket_id) or {}
    return {"title": data.get("title", ""), "description": data.get("description", "")}


# --- WebSuite → Deck ------------------------------------------------------------


def enqueue(kind: str, ticket_id, event_id=None, *, settings: DeckSettings, attachment_id=None) -> None:
    """In die Warteschlange der Konfiguration `settings` - der des Unternehmens des Tickets."""
    Outbox.objects.create(settings=settings, kind=kind, ticket_id=ticket_id, event_id=event_id, attachment_id=attachment_id)
    if kind != Outbox.ATTACHMENT:
        # Karte und Kommentar sind klein und gehen gleich hinaus; Anhaenge nur in ihrer Aufgabe.
        pk = settings.pk
        transaction.on_commit(lambda: _flush_quietly(pk))


def _flush_quietly(settings_pk) -> None:
    try:
        settings = DeckSettings.objects.filter(pk=settings_pk).first()
        if settings is not None and settings.ready:
            flush(client(settings), settings)
    except DeckError as error:
        log.warning("Deck nicht erreicht, bleibt in der Warteschlange: %s", error)


def label_for(deck: Deck, settings: DeckSettings, organization_id: str) -> int:
    """Das Label der Organisation - gibt es keins, wird es mit ihrem Namen angelegt und zugeordnet."""
    mine = LabelMapping.objects.filter(settings=settings)
    mapping = mine.filter(organization_id=organization_id, present=True).first()
    if mapping:
        return mapping.label_id
    name = external_value_of_organization(organization_id, settings.label_field)
    if not name:
        Organization = LabelMapping._meta.get_field("organization").related_model
        name = Organization.objects.values_list("name", flat=True).filter(pk=organization_id).first() or "Kunde"
    existing = next((label for label in deck.labels(settings.board_id) if label["title"].lower() == name.lower()), None)
    label = existing or deck.create_label(settings.board_id, name, LABEL_COLOR)
    LabelMapping.objects.update_or_create(settings=settings, label_id=label["id"], defaults={
        "label_title": label.get("title") or name, "organization_id": organization_id, "present": True})
    return label["id"]


def stack_for(settings: DeckSettings, status: str, stacks: list[dict] | None = None) -> int | None:
    if status == "open" and settings.inbox_stack_id:
        return settings.inbox_stack_id
    for stack_id, mapped in settings.stack_status.items():
        if mapped == status:
            return int(stack_id)
    return settings.inbox_stack_id


def flush(deck: Deck, settings: DeckSettings, *, attachments: bool = False) -> int:
    """
    Die Warteschlange abarbeiten - beim ersten Fehler aufhoeren, der Rest bleibt in Reihenfolge.
    Ohne `attachments` alles ausser den Anhaengen, mit nur die Anhaenge.
    """
    done = 0
    queue = Outbox.objects.filter(settings=settings)
    queue = queue.filter(kind=Outbox.ATTACHMENT) if attachments else queue.exclude(kind=Outbox.ATTACHMENT)
    for item in queue:
        try:
            _send(deck, settings, item)
        except DeckError as error:
            Outbox.objects.filter(pk=item.pk).update(attempts=item.attempts + 1, last_error=str(error)[:300])
            raise
        item.delete()
        done += 1
    return done


def _send(deck: Deck, settings: DeckSettings, item: Outbox) -> None:
    ticket = ticket_external(item.ticket_id)
    if ticket is None or not ticket["organization_id"]:
        return
    ref = CardRef.objects.filter(ticket_id=item.ticket_id).first()
    if item.kind == Outbox.CREATE_CARD:
        if ref is not None or (ticket["external_source"] == SOURCE and ticket["external_id"]):
            return
        stack = stack_for(settings, "open")
        if stack is None:
            raise DeckError(tr("Keine Spalte für neue Tickets eingestellt."))
        description = ticket["description"] + (f"\n\n— {ticket['number']} aus der WebSuite" if ticket["number"] else "")
        card = deck.create_card(settings.board_id, stack, ticket["title"], description.strip())
        if settings.ticket_label_id:
            deck.assign_label(settings.board_id, stack, card["id"], settings.ticket_label_id)
        deck.assign_label(settings.board_id, stack, card["id"], label_for(deck, settings, ticket["organization_id"]))
        set_ticket_external(item.ticket_id, SOURCE, settings.external_id(card["id"]))
        CardRef.objects.update_or_create(ticket_id=item.ticket_id, defaults={
            "settings": settings, "card_id": card["id"], "stack_id": stack})
        return
    if ref is None:
        raise DeckError(tr("Die Karte zu diesem Ticket fehlt noch."))
    if item.kind == Outbox.COMMENT:
        event = event_for_export(item.event_id)
        if event is None or event["external_id"]:
            return
        text = CUSTOMER_PREFIX.format(name=event["author"]) + " " + event["body"] if event["from_customer"] else event["body"]
        posted = deck.add_comment(ref.card_id, text)
        if posted and posted[0].get("id") is not None:
            set_event_external(item.event_id, str(posted[0]["id"]))
        return
    if item.kind == Outbox.ATTACHMENT:
        send_attachment(deck, settings, item, ticket, ref)
        return
    if item.kind == Outbox.CANCEL:
        # Wie bisher in n8n: nicht loeschen, sondern das Label „Storniert“.
        if settings.cancelled_label_id:
            deck.assign_label(settings.board_id, ref.stack_id, ref.card_id, settings.cancelled_label_id)
        return
    if item.kind == Outbox.MOVE:
        target = stack_for(settings, ticket["status"])
        if target and target != ref.stack_id:
            deck.move_card(settings.board_id, ref.stack_id, ref.card_id, target)
            CardRef.objects.filter(pk=ref.pk).update(stack_id=target)


def _remember(item: Outbox, state: dict) -> None:
    """Was schon draussen ist - geht danach etwas schief, faengt der naechste Versuch dort an."""
    item.state = state
    Outbox.objects.filter(pk=item.pk).update(state=state)


def _files_for(folder: dict, settings: DeckSettings) -> Files:
    connection = connections.get(folder.get("connection_id"), "nextcloud") or connections.get(settings.connection_id, "nextcloud")
    if connection is None:
        raise DeckError(tr("Keine Verbindung zu Nextcloud gewählt."))
    return Files.for_connection(connection)


def send_attachment(deck: Deck, settings: DeckSettings, item: Outbox, ticket: dict, ref: CardRef) -> None:
    """
    Ein Anhang hinaus: erst in den Ordner des Kunden (wenn er einen hat), dann an die Karte - nimmt
    Deck ihn dort nicht (alte Version ohne API v1.1, zu gross, abgelehnt), ein Kommentar mit Link.
    Netz- und Serverfehler bleiben Fehler: der Eintrag bleibt liegen und wird wiederholt.
    """
    data = attachment_for_export(item.attachment_id)
    if data is None:
        return  # inzwischen geloescht
    content = data["content"]
    if len(content) > MAX_ATTACHMENT:
        log.warning("Anhang %s ist zu gross fuer Deck (%s Bytes) - bleibt in der WebSuite", data["id"], len(content))
        return
    name = file_name(ticket["number"], data["name"])
    state = dict(item.state or {})
    folder = organization_folder(ticket["organization_id"])
    if folder and not state.get("file"):
        try:
            # Den Ordner aus dem CRM noch einmal pruefen - nichts verlaesst die Dateien des Benutzers.
            base, sub = clean_folder(folder["path"], limit=0), clean_folder(settings.attachment_folder)
        except ValueError as error:
            raise DeckError(str(error)) from error
        if base:
            target = "/" + "/".join(p for p in (base, sub) if p)
            files = _files_for(folder, settings)
            files.make_folders(target)
            stored = files.put_new(target, name, content, data["content_type"])
            state.update(file=stored["path"], link=files.link(target, stored["file_id"]))
            _remember(item, state)
    if state.get("file"):
        name = state["file"].rsplit("/", 1)[-1]  # mit Zaehler, wie er in Nextcloud heisst
    if state.get("card"):
        return
    try:
        deck.attach_file(settings.board_id, ref.stack_id, ref.card_id, name, content, data["content_type"])
    except DeckError as error:
        # Nicht erreichbar, Zugang falsch oder Deck gestoert: spaeter noch einmal.
        if error.status is None or error.status in (401, 403) or error.status >= 500:
            raise
        log.info("Deck nimmt den Anhang %s nicht (%s) - Kommentar mit Link", data["id"], error.status)
        where = state.get("link") or tr("nur in der WebSuite, am Ticket {number}", number=ticket["number"] or "")
        deck.add_comment(ref.card_id, f"{ATTACHMENT_PREFIX} {name} – {where}")
    _remember(item, {**state, "card": True})


def send_attachments() -> str:
    """Die Aufgabe `tickets.nextcloud_deck.attachments`: nur die Anhaenge der Warteschlangen, je Konfiguration."""
    sent, errors = 0, []
    for settings in DeckSettings.ready_ones():
        if not Outbox.objects.filter(settings=settings, kind=Outbox.ATTACHMENT).exists():
            continue
        try:
            sent += flush(client(settings), settings, attachments=True)
        except DeckError as error:
            errors.append(str(error))  # die anderen Unternehmen warten nicht darauf
    if errors:
        raise DeckError(" · ".join(errors)[:500])
    return f"Anhänge gesendet {sent}" if sent else "Nichts zu tun."


# --- Der Lauf ---------------------------------------------------------------------


def run_one(settings: DeckSettings) -> dict:
    """Eine Konfiguration: erst ihre Warteschlange, dann holen. Ihr Stand steht danach an ihr."""
    now = timezone.now()
    try:
        deck = client(settings)
        sent = flush(deck, settings)
        report = {**pull(deck, settings), "sent": sent}
    except DeckError as error:
        DeckSettings.objects.filter(pk=settings.pk).update(last_error=str(error)[:300], last_sync_at=now)
        raise
    except Exception as error:
        # Ein Fehler hier (nicht in Deck): ins Log, an der Konfiguration nur ein Satz ohne Interna.
        log.exception("Abgleich mit Deck (Konfiguration %s) gescheitert", settings.pk)
        message = tr("Der Abgleich ist gescheitert.")
        DeckSettings.objects.filter(pk=settings.pk).update(last_error=message, last_sync_at=now)
        raise DeckError(message) from error
    DeckSettings.objects.filter(pk=settings.pk).update(last_error="", last_sync_at=now, last_report=report)
    return report


def run() -> str:
    """
    Alle bereiten Konfigurationen nacheinander - als Aufgabe des Core und von „Jetzt abgleichen“
    (dort nur die sichtbaren oder die eines Unternehmens, `only_companies`). Scheitert eine, laufen
    die anderen weiter; der Lauf meldet die Fehler danach gesammelt.
    """
    wanted = only_companies.get()
    configs = [s for s in DeckSettings.ready_ones() if wanted is None or s.company_pk() in wanted]
    if not configs:
        return "Nicht eingerichtet."
    total = {"cards": 0, "created": 0, "updated": 0, "comments": 0, "sent": 0}
    errors = []
    for settings in configs:
        try:
            report = run_one(settings)
        except DeckError as error:
            errors.append(str(error))
            continue
        for key in total:
            total[key] += report.get(key, 0)
    if errors:
        raise DeckError(" · ".join(errors)[:500])
    return (f"{total['cards']} Karten · neu {total['created']} · geändert {total['updated']} · "
            f"Kommentare {total['comments']} · gesendet {total['sent']}")


def last_sync_age(settings: DeckSettings, now: datetime | None = None) -> float | None:
    if settings.last_sync_at is None:
        return None
    return ((now or timezone.now()) - settings.last_sync_at).total_seconds()
