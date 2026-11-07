"""
Demo-Daten der Tickets (Core 1.3.7) - Anliegen der Kunden aus dem CRM ueber die letzten 90 Tage,
mit Verlauf: Antworten an den Kunden (oeffentlich), interne Notizen, Antworten des Kunden und
Statuswechsel bis „erledigt“. Dieselben Schritte stehen mit Datum im Ereignisspeicher, damit die
Vorlagen „Erste Antwort“ und „Loesungszeit“ im KPI etwas zeigen. Geloescht wird mit der Vorgabe.

Seit Ticket 0.7 dazu: Kategorien, die Warteschlange „Support“ (eine Gruppe) mit Zuteilung reihum,
Textbausteine fuer alle (deutsch und englisch) und eigene des Team-Kontos.

Ein Kunde schreibt hier ohne Konto (`from_customer`, Name des Kontakts) - die Zugaenge des Portals
legt das Kunden-Portal danach an, mit eigenen Anliegen (`kundenportal_demo`).
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.database.actor import acting_as
from core.backend.i18n import tr_later
from core.backend.platform import event_log

from .models import Ticket, TicketEvent, TicketPersonalTemplates, TicketRouting, TicketTemplates

#: Kategorie je Betreff der Vorlagen (Ticket 0.7) - was fehlt, bleibt ohne.
CATEGORIES = {"Drucker im Büro druckt nicht mehr": "technik", "Kasse startet nicht": "technik",
              "WLAN im Besprechungsraum fällt aus": "technik", "Webseite lädt sehr langsam": "technik",
              "E-Mails landen im Spam": "technik", "Neue Mitarbeiterin braucht Zugang": "zugang",
              "Passwort vergessen": "zugang", "Rechnung doppelt erhalten": "rechnung"}
QUEUE = "Support"

TEMPLATE_ITEMS = [
    {"id": "6f0b3a52-1d1e-4c39-9a7e-1c5a0d4a7c01", "name": "Danke für die Meldung", "shortcut": "danke",
     "body": "Hallo {vorname},\n\ndanke für Ihre Meldung zu {nummer}. Wir kümmern uns heute darum.\n\nViele Grüße\n{bearbeiter}",
     "body_en": "Hello {first_name},\n\nthank you for reporting {number}. We will take care of it today.\n\nBest regards\n{agent}"},
    {"id": "6f0b3a52-1d1e-4c39-9a7e-1c5a0d4a7c02", "name": "Erledigt - bitte bestätigen", "shortcut": "erledigt",
     "body": "Hallo {vorname},\n\ndas Anliegen „{titel}“ ist aus unserer Sicht gelöst. Melden Sie sich gern, falls nicht.\n\n{bearbeiter_vorname}",
     "body_en": "Hello {first_name},\n\nwe consider “{title}” solved. Just let us know if it is not.\n\n{agent_first_name}"},
    {"id": "6f0b3a52-1d1e-4c39-9a7e-1c5a0d4a7c03", "name": "Fernwartung", "shortcut": "fern",
     "body": "Wir schalten uns per Fernwartung auf - bitte halten Sie den Rechner eingeschaltet.", "body_en": ""},
]
PERSONAL_ITEMS = [
    {"id": "6f0b3a52-1d1e-4c39-9a7e-1c5a0d4a7c11", "name": "Rückruf", "shortcut": "rueckruf",
     "body": "Ich rufe Sie heute bis 16 Uhr zurück. Viele Grüße, {bearbeiter_vorname}",
     "body_en": "I will call you back today by 4 pm. Best regards, {agent_first_name}"},
]


def _setup(context) -> None:
    """Kategorien, Warteschlange „Support“ (reihum), Textbausteine - vor den Tickets, damit sie passen."""
    from django.contrib.auth.models import Group

    # Die Gruppe gibt es; Mitglieder bekommt sie auf der Demo nicht - die Zugaenge der Demo bleiben ohne
    # Gruppen (das Zuruecksetzen raeumt sie ab), reihum ist nur eingestellt.
    Group.objects.get_or_create(name=QUEUE)
    routing = TicketRouting.shared()
    routing.categories = [{"key": "technik", "label": "Technik"}, {"key": "zugang", "label": "Zugänge"},
                          {"key": "rechnung", "label": "Rechnung"}]
    routing.queues = [QUEUE]
    routing.rules = [{"category": "technik", "queue": QUEUE, "assign_to": None},
                     {"category": "zugang", "queue": QUEUE, "assign_to": None}]
    routing.assign = {"organization_owner": False, "round_robin": [QUEUE]}
    routing.save()
    templates = TicketTemplates.shared()
    templates.items = TEMPLATE_ITEMS
    templates.save()
    TicketPersonalTemplates.objects.update_or_create(user=context.team, defaults={"items": PERSONAL_ITEMS})

#: Betreff, Beschreibung, Prioritaet, Verlauf als (wer, Text, oeffentlich), Status am Ende.
TEMPLATES = [
    ("Drucker im Büro druckt nicht mehr", "Seit gestern kommt beim Drucken nur noch eine Fehlermeldung.", "normal",
     [("team", "Danke für die Meldung - wir schalten uns gleich per Fernwartung auf.", True),
      ("team", "Treiber nach Update kaputt, neu installiert.", False),
      ("kunde", "Läuft wieder, danke!", True)], Ticket.DONE),
    ("Neue Mitarbeiterin braucht Zugang", "Ab Montag bekommen wir Verstärkung, bitte E-Mail und Zugänge anlegen.",
     "normal", [("team", "Gern - schicken Sie uns bitte Vor- und Nachname.", True)], Ticket.WAITING),
    ("Webseite lädt sehr langsam", "Die Startseite braucht über zehn Sekunden.", "high",
     [("team", "Wir prüfen den Server und melden uns heute noch.", True),
      ("team", "Bilder auf der Startseite sind 8 MB groß - verkleinern.", False)], Ticket.IN_PROGRESS),
    ("Rechnung doppelt erhalten", "Die Rechnung für Oktober kam zweimal per Post.", "low",
     [("team", "Das war ein Fehler beim Versand, die zweite können Sie vernichten.", True)], Ticket.DONE),
    ("E-Mails landen im Spam", "Unsere Angebote kommen bei Kunden im Spam-Ordner an.", "high",
     [("team", "SPF-Eintrag fehlt beim Anbieter der Domain.", False),
      ("team", "Wir haben den DNS-Eintrag ergänzt, bitte morgen noch einmal testen.", True),
      ("kunde", "Klappt jetzt, vielen Dank.", True)], Ticket.DONE),
    ("Schulungstermin verschieben", "Können wir die Schulung um eine Woche verschieben?", "low",
     [("team", "Ja, neuer Termin ist eingetragen.", True)], Ticket.DONE),
    ("Kasse startet nicht", "Die Kasse bleibt im Ladebildschirm hängen.", "high", [], Ticket.OPEN),
    ("Angebot für zweiten Standort", "Wir eröffnen eine Filiale und brauchen dieselbe Ausstattung.", "normal",
     [("team", "Wir stellen das Angebot bis Freitag zusammen.", True),
      ("team", "Mengen aus dem ersten Projekt übernehmen.", False)], Ticket.IN_PROGRESS),
    ("Passwort vergessen", "Ich komme nicht mehr ins Postfach.", "normal",
     [("team", "Wir haben das Passwort zurückgesetzt, der Link kommt per SMS.", True)], Ticket.DONE),
    ("WLAN im Besprechungsraum fällt aus", "Immer nachmittags bricht die Verbindung ab.", "normal",
     [("team", "Wir kommen Donnerstag vorbei und messen nach.", True)], Ticket.WAITING),
]

STEPS = {Ticket.OPEN: [], Ticket.IN_PROGRESS: [Ticket.IN_PROGRESS], Ticket.WAITING: [Ticket.IN_PROGRESS, Ticket.WAITING],
         Ticket.DONE: [Ticket.IN_PROGRESS, Ticket.DONE]}


def create(context) -> dict:
    from .webhook_events import ticket_data

    rng = context.random("tickets")
    now = context.now
    customers = [o for o in context.results.get("crm", {}).get("organizations", []) if o["status"] == "kunde"]
    _setup(context)
    count = 0
    for org in customers:
        for title, description, priority, history, status in rng.sample(TEMPLATES, rng.randint(2, 3)):
            team = rng.choice([context.admin, context.team])
            with acting_as(team):
                ticket = Ticket.objects.create(
                    user=team, organization_id=org["id"], company_id=org["company_id"],
                    contact_id=org["contact_ids"][0] if org["contact_ids"] else None, title=title,
                    description=description, priority=priority, assigned_to=team, category=CATEGORIES.get(title, ""))
                for who, text, public in history:
                    TicketEvent.objects.create(ticket=ticket, user=team if who == "team" else None,
                                               kind=TicketEvent.COMMENT, body=text, public=public,
                                               from_customer=who == "kunde",
                                               author_name="" if who == "team" else org["name"])
                for step in STEPS[status]:
                    ticket.status = step
                    ticket.save()
            _backdate(rng, ticket, now, ticket_data, team)
            count += 1
    if getattr(context, "scale", 1) > 1:
        count += bulk(context, BULK_PER_SCALE * context.scale)
    return {"summary": tr_later("{count} Tickets", count=count)}


#: Je Faktor (`DemoContext.scale`, Core 1.3.8) so viele Tickets mehr - `--scale 1000` gibt 100 000, je
#: mit Eintrag „angelegt“ und einer Antwort (200 000 Eintraege im Verlauf).
BULK_PER_SCALE = 100
BATCH = 2000


def bulk(context, count: int) -> int:
    """Masse fuer den Leistungstest - mit `bulk_create`, an den Organisationen der Masse des CRM."""
    from django.db.models import Max

    rng = context.random("tickets.bulk")
    now = context.now
    orgs = context.results.get("crm", {}).get("bulk") or context.results.get("crm", {}).get("organizations", [])
    if not orgs:
        return 0
    users = [context.admin, context.team]
    statuses = [s for s, _ in Ticket.STATUSES]
    start = (Ticket.objects.filter(parent="").aggregate(m=Max("number"))["m"] or 0) + 1
    for offset in range(0, count, BATCH):
        tickets = []
        for index in range(offset, min(count, offset + BATCH)):
            org = orgs[index % len(orgs)]
            title, description, priority, _history, _status = TEMPLATES[index % len(TEMPLATES)]
            status = rng.choice(statuses)
            created = now - timedelta(days=rng.randint(0, 720), hours=rng.randint(0, 23))
            tickets.append(Ticket(
                user=users[index % 2], organization_id=org["id"], company_id=org["company_id"], title=title,
                description=description, priority=priority, status=status, assigned_to=users[(index // 3) % 2],
                number=start + index, parent="", display_id=f"T{start + index}",
                first_response_at=created + timedelta(hours=rng.randint(1, 30)),
                closed_at=created + timedelta(days=rng.randint(1, 10)) if status == Ticket.DONE else None))
        Ticket.objects.bulk_create(tickets)
        events = []
        for ticket in tickets:
            events.append(TicketEvent(ticket=ticket, user=ticket.user, kind=TicketEvent.CREATED))
            events.append(TicketEvent(ticket=ticket, user=ticket.user, kind=TicketEvent.COMMENT, public=True,
                                      body="Danke für die Meldung - wir kümmern uns."))
        TicketEvent.objects.bulk_create(events)
        # Dieselben Schritte im Ereignisspeicher - die Vorlagen des KPI rechnen darauf.
        log = []
        for ticket in tickets:
            base = {"subject_type": "tickets.ticket", "subject_id": str(ticket.pk), "actor": ticket.user,
                    "company": ticket.company_id}
            born = now - timedelta(days=rng.randint(0, 180), hours=rng.randint(0, 23))
            log.append({**base, "kind": "tickets.ticket.created", "at": born, "properties": {"priority": ticket.priority}})
            log.append({**base, "kind": "tickets.ticket.commented", "at": born + timedelta(hours=rng.randint(1, 30)),
                        "properties": {"public": True, "from_customer": False}})
            if ticket.status == Ticket.DONE:
                log.append({**base, "kind": "tickets.ticket.closed", "at": born + timedelta(days=rng.randint(1, 10))})
        event_log.record_many("tickets", log)
    return count


def _backdate(rng, ticket, now, ticket_data, actor) -> None:
    """Verlauf auf Tage und Stunden verteilen - und dieselben Schritte in den Ereignisspeicher."""
    born = now - timedelta(days=rng.randint(1, 85), hours=rng.randint(0, 10))
    at = born
    events = list(ticket.events.order_by("created_at", "pk"))
    first_response = None
    for event in events:
        TicketEvent.objects.filter(pk=event.pk).update(created_at=at)
        data = ticket_data(ticket, event)
        kind = {TicketEvent.CREATED: "tickets.ticket.created", TicketEvent.COMMENT: "tickets.ticket.commented",
                TicketEvent.STATUS_CHANGE: "tickets.ticket.status_changed"}.get(event.kind)
        if kind:
            extra = {"comment": event.body, "public": event.public} if event.kind == TicketEvent.COMMENT else {
                "status_from": event.status_from, "status_to": event.status_to} if event.kind == TicketEvent.STATUS_CHANGE else {}
            event_log.record(kind, source="tickets", subject_type="tickets.ticket", subject_id=str(ticket.pk),
                             actor=event.user or actor, properties={**data, **extra}, at=at)
            if event.kind == TicketEvent.STATUS_CHANGE and event.status_to == Ticket.DONE:
                event_log.record("tickets.ticket.closed", source="tickets", subject_type="tickets.ticket",
                                 subject_id=str(ticket.pk), actor=actor, properties={**data, **extra}, at=at)
        if first_response is None and event.kind != TicketEvent.CREATED and not event.from_customer:
            first_response = at
        at = min(now, at + timedelta(hours=rng.randint(1, 30)))
    Ticket.objects.filter(pk=ticket.pk).update(
        created_at=born, updated_at=at, first_response_at=first_response,
        closed_at=at if ticket.status == Ticket.DONE else None)
