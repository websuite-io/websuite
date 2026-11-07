"""
Was die Tickets zur Sicherung beitragen - nach demselben Muster wie das CRM.

Exportiert wird alles (die Tickets gehören dem Team). Eingelesen wird nur, was fehlt;
eine vorhandene Zeile bleibt unberührt. „Alles ersetzen" löscht nichts - ersetzt werden
die Daten eines Kontos, und die Tickets gehören allen. Eingelesen wird mit `bulk_create`,
ohne Signale: Nummern und Verlauf kommen aus der Datei.

Verweise auf das CRM (Organisation, Kontakt) bleiben nur, wenn es die Zeile gibt;
sonst steht das Ticket ohne. Die Modelle des CRM kommen über die Fremdschlüssel,
nicht über einen Import.

Je Unternehmen (Core 1.3.5): exportiert werden die Tickets der Unternehmen des Kontos; beim Einlesen
steht in jeder Zeile `company_id` (der Core setzt es, `backup.with_companies`). Eine Organisation, die
bei getrennter Kartei einem anderen Unternehmen gehört, fällt weg - das Ticket bleibt ohne sie.
"""

import re
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db.models import Count, Max, Sum

from core.backend.database.companies import first_company, restore_company
from core.backend.platform.backup import as_int, as_time, as_uuid
from modules.crm.public import organization_fits_company

from .attachments import detect
from .models import Ticket, TicketAttachment, TicketEvent


class TicketsBackup:
    module = "tickets"
    order = 40

    def tables(self):
        return ("tickets_tickets", "tickets_events", "tickets_attachments")

    def _attachments(self, user):
        """
        Die Anhänge, deren Zeilen die Sicherung dieses Kontos enthaelt - dieselbe Grenze wie
        `backup.export_tables` (Leserecht, Unternehmen des Kontos, Papierkorb); nie mehr Dateien als Zeilen.
        """
        from ninja.errors import HttpError

        from core.backend.database.companies import member_ids
        from core.backend.database.db_api import hidden_columns
        from core.backend.registry import TABLES

        table = TABLES["tickets_attachments"]
        try:
            hidden_columns(table, user)
        except HttpError:
            return TicketAttachment.objects.none()
        queryset = table.model.objects.all() if table.shared else table.model.objects.filter(user=user)
        if table.fixed:
            queryset = queryset.filter(**table.fixed)
        if table.company_scoped:
            queryset = table.limit_companies(queryset, member_ids(user))
        return queryset

    def files(self, user):
        """Die Dateien der Anhänge - unter dem Pfad, der in der Zeile steht (`file`)."""
        for attachment in self._attachments(user).exclude(file="").iterator():
            yield attachment.file.name, attachment.file

    def file_stats(self, user):
        stats = self._attachments(user).aggregate(count=Count("id"), bytes=Sum("size"))
        return stats["count"] or 0, stats["bytes"] or 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        known_companies: dict = {}

        def company_of(value):
            """Das Unternehmen der Zeile - meist schon vom Core gesetzt (`with_companies`), sonst wie dort."""
            key = str(value or "")
            if key not in known_companies:
                known_companies[key] = as_uuid(restore_company(user, value) or first_company().pk)
            return known_companies[key]

        users = set(get_user_model().objects.values_list("pk", flat=True))
        Organization = Ticket._meta.get_field("organization").related_model
        Contact = Ticket._meta.get_field("contact").related_model
        organizations = set(Organization.objects.values_list("pk", flat=True))
        # Die Kennung der Organisation - eine Nummer aus der Datei gilt nur, wenn sie dazu passt.
        prefixes = dict(Organization.objects.values_list("pk", "display_id"))
        contacts = set(Contact.objects.values_list("pk", flat=True))
        tickets = set(Ticket.objects.values_list("pk", flat=True))
        taken = {d.lower() for d in Ticket.objects.exclude(display_id="").values_list("display_id", flat=True)}
        events = set(TicketEvent.objects.values_list("pk", flat=True))
        skipped = 0

        def person(value):
            # Nur ein Administrator spielt Zeilen unter fremdem Namen ein - sonst stuende im Portal
            # ein Kommentar „von Admin X“, den ein Teammitglied in die Datei geschrieben hat.
            pk = as_int(value, None)
            if not user.is_staff:
                return user.pk if pk is not None else None
            return pk if pk in users else None

        from .routing import settings_for

        routing_of: dict = {}
        team_of: dict = {}

        def routed(company, category, queue):
            """Kategorie und Warteschlange (Ticket 0.6) nur, wenn das Unternehmen sie kennt."""
            key = str(company)
            if key not in routing_of:
                routing_of[key] = settings_for(company)
            found = routing_of[key]
            category = str(category or "")[:60]
            queue = str(queue or "")[:150]
            return (category if category in {c.get("key") for c in found.categories or []} else "",
                    queue if queue in (found.queues or []) else "")

        def assignee(company, value):
            """Zustaendig nur jemand aus dem Team des Unternehmens - nie ein Portal-Konto (Ticket 0.6)."""
            from core.backend.database.companies import team_members

            pk = person(value)
            if pk is None:
                return None
            key = str(company)
            if key not in team_of:
                team_of[key] = set(team_members([company]).values_list("pk", flat=True))
            return pk if pk in team_of[key] else None

        new_tickets = []
        for row in data.get("tickets_tickets") or []:
            pk = as_uuid(row.get("id"))
            if pk is None or pk in tickets:
                skipped += pk is not None
                continue
            # Die Nummer bleibt, wenn sie frei ist; eine Sicherung von vor dem 25.10.2026 hat nur `T{n}`.
            number = as_int(row.get("number"), None)
            display_id = str(row.get("display_id") or "")[:80]
            parent = str(row.get("parent") or "")[:60]
            organization = as_uuid(row.get("organization_id"))
            own = prefixes.get(organization, "") if organization in organizations else ""
            # Nur eine Nummer, die zur Organisation der Zeile gehört (ihre Kennung vorn, sonst nur
            # Buchstaben und Ziffern) - eine präparierte Datei belegt keine fremde und keine in
            # anderer Schreibweise (Sicherheits-Review 25.10.2026).
            # Nach der Kennung keine Ziffer: `O1` ist nicht der Anfang von `O12…`.
            fits = (parent.startswith(own) and not parent[len(own):len(own) + 1].isdigit()
                    and re.fullmatch(r"[A-Za-z0-9]*", parent) and (bool(own) or not parent))
            if (not display_id or display_id.lower() in taken or display_id != f"{parent}T{number}"
                    or not fits):
                display_id, parent = "", ""
            organization = as_uuid(row.get("organization_id"))
            contact = as_uuid(row.get("contact_id"))
            company = company_of(row.get("company_id"))
            if organization in organizations and not organization_fits_company(organization, company):
                organization, contact = None, None
                display_id, parent = "", ""
            category, queue = routed(company, row.get("category"), row.get("queue"))
            new_tickets.append(Ticket(
                id=pk,
                category=category,
                queue=queue,
                user_id=person(row.get("user_id")) or user.pk,
                company_id=company,
                number=number,
                parent=parent,
                display_id=display_id,
                title=str(row.get("title") or "")[:300] or "Ohne Titel",
                description=str(row.get("description") or ""),
                status=row.get("status") if row.get("status") in dict(Ticket.STATUSES) else Ticket.OPEN,
                priority=row.get("priority") if row.get("priority") in dict(Ticket.PRIORITIES) else "normal",
                organization_id=organization if organization in organizations else None,
                contact_id=contact if contact in contacts else None,
                assigned_to_id=assignee(company, row.get("assigned_to_id")),
                closed_at=as_time(row.get("closed_at")),
            ))
            tickets.add(pk)
            if display_id:
                taken.add(display_id.lower())
        Ticket.objects.bulk_create(new_tickets)
        # Wer ohne gültige Nummer kam, bekommt eine an seiner Organisation (`Ticket.save`) - die alte
        # Zahl, wenn sie dort frei ist.
        for ticket in Ticket.objects.filter(display_id="").order_by("created_at"):
            # Ohne Einordnen: die Zuordnungen zu Projekten kommen aus derselben Sicherung.
            ticket.place_in_parent = False
            ticket.save()

        new_events = []
        for row in data.get("tickets_events") or []:
            pk = as_uuid(row.get("id"))
            ticket = as_uuid(row.get("ticket_id"))
            if pk is None or pk in events or ticket not in tickets:
                skipped += pk is not None
                continue
            kind = row.get("kind") if row.get("kind") in dict(TicketEvent.KINDS) else TicketEvent.COMMENT
            event = TicketEvent(
                id=pk, ticket_id=ticket, user_id=person(row.get("user_id")), kind=kind,
                body=str(row.get("body") or ""), status_from=str(row.get("status_from") or ""),
                status_to=str(row.get("status_to") or ""),
                changes=row.get("changes") if isinstance(row.get("changes"), dict) else {},
                public=row.get("public") is True, from_customer=row.get("from_customer") is True,
                merged_from=str(row.get("merged_from") or "")[:80],
            )
            new_events.append(event)
            events.add(pk)
        created = TicketEvent.objects.bulk_create(new_events)
        # `created_at` setzt Django beim Anlegen - die Zeit aus der Datei gilt.
        times = {as_uuid(r.get("id")): as_time(r.get("created_at")) for r in data.get("tickets_events") or []}
        for event in created:
            if times.get(event.pk):
                TicketEvent.objects.filter(pk=event.pk).update(created_at=times[event.pk])

        # Anhänge: nur mit ihrem Eintrag und ihrer Datei; die Datei bekommt einen neuen Pfad.
        attachments = set(TicketAttachment.objects.values_list("pk", flat=True))
        restored = 0
        for row in data.get("tickets_attachments") or []:
            pk = as_uuid(row.get("id"))
            ticket, event = as_uuid(row.get("ticket_id")), as_uuid(row.get("event_id"))
            if pk is None or pk in attachments or ticket not in tickets or event not in events:
                skipped += pk is not None
                continue
            content = open_file(str(row.get("file") or ""))
            if content is None:
                skipped += 1
                continue
            attachment = TicketAttachment(
                id=pk, ticket_id=ticket, event_id=event, user_id=person(row.get("user_id")),
                name=str(row.get("name") or "datei")[:255], size=len(content),
                # Der Typ kommt aus dem Inhalt, nie aus der Datei - wie beim Hochladen (`attachments.detect`).
                content_type=detect(content[:16]),
                source=str(row.get("source") or "")[:40], external_id=str(row.get("external_id") or "")[:140],
            )
            attachment.file.save(attachment.name, ContentFile(content), save=True)
            written_paths.append(attachment.file.name)
            attachments.add(pk)
            restored += 1

        written = {"Tickets": len(new_tickets), "Ticket-Verlauf": len(new_events), "Anhänge": restored}
        if skipped:
            written["Tickets: schon vorhanden oder ohne Bezug"] = skipped
        return written
