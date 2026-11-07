"""
Tickets zusammenfuehren (Ticket 0.6): ein doppeltes Ticket (`source`) geht in ein anderes (`target`).

Was mitzieht: der ganze Verlauf (Eintraege tragen danach `merged_from` mit der alten Nummer), alle
Anhaenge, und ueber das Signal `ticket_merged` was Erweiterungen am Ticket haben (Mails und Empfaenger
der Antworten bei `tickets.mail`). Am Ziel steht ein Eintrag „zusammengefuehrt“ mit Titel und
Beschreibung der Quelle - nur fuer das Team. Die Quelle wird geloescht; ihre Kennung, ihre Nummer und
ihre Herkunft fuehren zum Ziel (`TicketAlias`) - auch eine spaetere Mail in ihrer Unterhaltung.

Geprueft wird fuer Vorschau und Lauf gleich (`plan`), nach den Lehren aus dem Zusammenfuehren im CRM
(Review vom 28.10.2026):

- **Beide Tickets** sieht das Konto und darf es aendern (`base_queryset(..., write=True)`), und ihre
  Organisationen sieht es im CRM. Sonst gibt es sie nicht (404).
- **Dasselbe Unternehmen**; **dieselbe Organisation** - oder eines der beiden hat keine. Dann aendert
  sich, welche Kunden im Portal den Verlauf lesen: das braucht `confirm_portal`. Zwei verschiedene
  Organisationen gehen nie (der Verlauf des einen Kunden kaeme zum anderen).
- **Was nicht mitziehen kann, haelt an** (`blocked`): Tickets aus einem anderen System (Deck, Helpdesk,
  NocoDB …) - dort zusammenfuehren; Erweiterungen melden ueber `ticket_merge_check`.
- **Nichts geht still verloren:** Zusatzfelder der Quelle nennt die Vorschau (`lost`).
- Der Lauf: nur mit `confirm`, frisch angemeldet, nur mit Sitzung (nie Schluessel oder MCP), auf der
  Demo zu (`session_only` am Router), gebremst; beide Zeilen gesperrt (`select_for_update`), eine
  inzwischen zusammengefuehrte ergibt 409.
"""

from django.db import transaction
from django.dispatch import Signal
from django.utils import timezone

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from .models import Ticket, TicketAlias, TicketAttachment, TicketEvent

#: Vor dem Zusammenfuehren (Vorschau und Lauf): `source`, `target`. Ein Empfaenger gibt eine Liste von
#: `{"blocked": text}` oder `{"moves": {art: zahl}}` zurueck.
ticket_merge_check = Signal()
#: Nach dem Umzug, noch in derselben Transaktion: `source_id`, `target_id`, `source_display_id`, `user`.
ticket_merged = Signal()

#: Herkuenfte, deren Tickets zusammengehen - die anderen spiegelt ein anderes System.
MERGEABLE_SOURCES = ("", "mail", "webform")


class MergeConflict(Exception):
    """Eines der Tickets gibt es so nicht mehr (inzwischen zusammengefuehrt oder geloescht)."""


def plan(source: Ticket, target: Ticket, user) -> dict:
    from core.backend.database import custom_fields

    if source.pk == target.pk:
        raise DataRuleError(tr("Ein Ticket lässt sich nicht mit sich selbst zusammenführen."))
    blocked = []
    if str(source.company_id) != str(target.company_id):
        blocked.append(tr("Die Tickets gehören zu verschiedenen Unternehmen."))
    if source.organization_id and target.organization_id and source.organization_id != target.organization_id:
        blocked.append(tr("Die Tickets gehören zu verschiedenen Organisationen - der Verlauf des einen Kunden käme zum anderen."))
    for ticket in (source, target):
        if ticket.external_source not in MERGEABLE_SOURCES:
            blocked.append(tr("{number} kommt aus einem anderen System ({source}) - dort zusammenführen.",
                              number=ticket.display_id, source=ticket.external_source))
    moves = {"events": source.events.count(), "attachments": source.attachments.count()}
    for _receiver, answer in ticket_merge_check.send(sender=Ticket, source=source, target=target):
        for item in answer or []:
            if item.get("blocked"):
                blocked.append(str(item["blocked"]))
            for key, value in (item.get("moves") or {}).items():
                moves[key] = moves.get(key, 0) + int(value)
    # Welche Kunden den Verlauf im Portal lesen, aendert sich, wenn die Organisationen nicht gleich sind.
    # (Zwei verschiedene gehen nie; hier hat eines keine - das Ziel bekommt dann die der Quelle.)
    portal = source.organization_id != target.organization_id
    lost = []
    if custom_fields.customizable("tickets_tickets") and any(
            v not in (None, "", [], False) for v in custom_fields.values_for("tickets_tickets", [source.pk]).get(
                str(source.pk), {}).values()):
        lost.append("custom_fields")
    return {
        "source": {"id": str(source.pk), "number": source.display_id, "title": source.title,
                   "organization_name": source.organization.name if source.organization_id else ""},
        "target": {"id": str(target.pk), "number": target.display_id, "title": target.title,
                   "organization_name": target.organization.name if target.organization_id else ""},
        "moves": moves, "blocked": blocked, "portal": bool(portal), "lost": lost,
    }


def merge(source_id, target_id, user, *, confirm_portal: bool = False, confirm_loss: bool = False) -> dict:
    with transaction.atomic():
        locked = {str(t.pk): t for t in Ticket.objects.select_for_update().filter(pk__in=[source_id, target_id])
                  .order_by("pk")}
        source, target = locked.get(str(source_id)), locked.get(str(target_id))
        if source is None or target is None:
            raise MergeConflict(tr("Eines der Tickets gibt es nicht mehr - vielleicht wurde es eben zusammengeführt."))
        found = plan(source, target, user)
        if found["blocked"]:
            raise DataRuleError(found["blocked"][0])
        if found["portal"] and not confirm_portal:
            raise DataRuleError(tr("Danach lesen andere Kunden den Verlauf im Portal - bitte eigens bestätigen."))
        if found["lost"] and not confirm_loss:
            # Nichts geht still verloren (Lehre aus dem CRM): Zusatzfelder der Quelle eigens bestaetigen.
            raise DataRuleError(tr("Die Zusatzfelder des doppelten Tickets gehen verloren - bitte eigens bestätigen."))
        old = source.display_id
        events = TicketEvent.objects.filter(ticket=source)
        events.filter(merged_from="").update(merged_from=old)
        moved_events = events.update(ticket=target)
        moved_files = TicketAttachment.objects.filter(ticket=source).update(ticket=target)
        body = "\n\n".join(p for p in (f"{old} {source.title}".strip(), source.description) if p)[:20_000]
        TicketEvent.objects.create(ticket=target, user=user, kind=TicketEvent.MERGED, body=body, public=False,
                                   merged_from=old)
        TicketAlias.objects.filter(target=source).update(target=target)
        TicketAlias.objects.create(old_id=source.pk, display_id=old, target=target, merged_by=user,
                                   external_source=source.external_source, external_id=source.external_id)
        if target.organization_id is None and source.organization_id:
            Ticket.objects.filter(pk=target.pk).update(organization_id=source.organization_id,
                                                       contact_id=target.contact_id or source.contact_id)
        ticket_merged.send(sender=Ticket, source_id=str(source.pk), target_id=str(target.pk), source_display_id=old,
                           user=user)
        # Endgueltig, nicht in den Papierkorb (Core 1.3.8): der Alias fuehrt die alte Nummer weiter.
        source.hard_delete()
        Ticket.objects.filter(pk=target.pk).update(updated_at=timezone.now())
    return {"target": str(target.pk), "number": target.display_id,
            "moved": {"events": moved_events, "attachments": moved_files}}


def resolve(value: str, visible=None):
    """
    Wohin eine alte Kennung oder Nummer fuehrt - die Kennung des Ziels oder `None`. `visible`: nur
    Ziele unter diesen Tickets (eine Nummer kann es in mehreren Unternehmen gegeben haben).
    """
    value = str(value or "").strip()
    import uuid

    aliases = TicketAlias.objects.all()
    if visible is not None:
        aliases = aliases.filter(target__in=visible)
    try:
        alias = aliases.filter(old_id=uuid.UUID(value)).first()
    except ValueError:  # keine Kennung, vielleicht eine Nummer
        alias = None
    if alias is None:
        alias = aliases.filter(display_id=value).order_by("-created_at").first()
    return str(alias.target_id) if alias else None


def merged_into(external_source: str, external_id: str):
    """Das Ziel eines zusammengefuehrten Tickets mit dieser Herkunft - fuer Erweiterungen (`public/`)."""
    if not external_id:
        return None
    alias = TicketAlias.objects.filter(external_source=external_source, external_id=str(external_id)).select_related(
        "target").order_by("-created_at").first()
    return alias.target if alias else None
