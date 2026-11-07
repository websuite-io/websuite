"""
Meldungen der Glocke fuer das Team (Ticket 0.6) - ueber `notify()` des Core.

- **Zugeteilt:** wer ein Ticket bekommt - nicht, wer es sich selbst nimmt.
- **Antwort des Kunden:** an den Zustaendigen; ohne Zustaendigen an die Gruppe der Warteschlange.
- **Frist bald faellig:** an den Zustaendigen, je Ticket und Frist einmal (vom Zeitplan `tickets.sla`).

Jedes Konto schaltet jede Art fuer sich ab (`TicketNotifySettings`, „Benachrichtigungen“ in der
Liste). Gemeldet wird nur, wer zum Team des Unternehmens gehoert und das Modul sieht (`notify` prueft
das Modul) - nie ein Portal-Konto. Der Text ist ein Schluessel mit Nummer und Titel; mehr steht nicht
darin.
"""


from core.backend.database.companies import team_members

#: An so viele Konten einer Gruppe hoechstens.
MAX_GROUP = 25


def wants(user_id, kind: str) -> bool:
    from .models import TicketNotifySettings

    row = TicketNotifySettings.objects.filter(user_id=user_id).values(kind).first()
    return True if row is None else bool(row[kind])


def _send(users, ticket, key: str, kind: str, dedupe: str = "") -> int:
    from core.backend.platform.notifications import notify

    sent = 0
    for user in users:
        if not wants(user.pk, kind):
            continue
        if notify(user, module="tickets", key=key, params={"number": ticket.display_id, "title": ticket.title[:120]},
                  href=f"/tickets/ticket/{ticket.pk}", dedupe=dedupe):
            sent += 1
    return sent


def _team(ticket):
    return team_members([ticket.company_id] if ticket.company_id else [])


def assigned(ticket, author) -> int:
    if not ticket.assigned_to_id or (author is not None and author.pk == ticket.assigned_to_id):
        return 0
    return _send(_team(ticket).filter(pk=ticket.assigned_to_id), ticket, "tickets.notify.assigned", "assigned")


def customer_reply(ticket) -> int:
    team = _team(ticket)
    if ticket.assigned_to_id:
        users = team.filter(pk=ticket.assigned_to_id)
    elif ticket.queue:
        users = team.filter(groups__name=ticket.queue)[:MAX_GROUP]
    else:
        return 0
    return _send(users, ticket, "tickets.notify.reply", "reply")


def due_soon(ticket, kind: str, deadline) -> int:
    if not ticket.assigned_to_id:
        return 0
    return _send(_team(ticket).filter(pk=ticket.assigned_to_id), ticket, f"tickets.notify.due.{kind}", "due",
                 dedupe=f"due-{ticket.pk}-{kind}-{deadline.isoformat()}")


def settings_of(user) -> dict:
    from .models import TicketNotifySettings

    row = TicketNotifySettings.objects.filter(user=user).first()
    return {"assigned": row.assigned if row else True, "reply": row.reply if row else True,
            "due": row.due if row else True, "away": row.away if row else False}


def save_settings(user, body: dict) -> dict:
    from .models import TicketNotifySettings

    values = {key: body.get(key) is True for key in ("assigned", "reply", "due", "away") if key in body}
    TicketNotifySettings.objects.update_or_create(user=user, defaults=values)
    return settings_of(user)


