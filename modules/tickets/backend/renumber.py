"""
Eine Organisation hat eine neue Nummer (`crm/public`, `organization_renumbered`, einmal beim
Umstellen auf die KontaktID): die Tickets, deren Nummer mit ihr beginnt, ziehen mit - `parent` und
`display_id` (`O5T3` -> `O10012T3`, `O5PR1T2` -> `O10012PR1T2`). `number` bleibt.

Nach dem Anfang der Nummer, nicht nach `organization`: die Nummer haengt an der Organisation beim
Anlegen, auch wenn das Ticket spaeter woanders hinkam.
"""

from django.db.models import Max

from modules.crm.public import replace_number_prefix

from .models import Ticket


def on_organization_renumbered(sender, organization_id, old, new, **kwargs) -> dict:
    count = replace_parent_prefix(old, new)
    return {"tickets": count} if count else {}


def replace_parent_prefix(old: str, new: str) -> int:
    """
    Tickets, deren Nummer mit `old` beginnt (danach keine Ziffer), beginnen danach mit `new` - auch
    fuer ein Projekt, das eine neue Nummer bekommt (`project_renumbered`, ueber `tickets/public`).
    Rueckgabe: wie viele.
    """
    if not old:
        return 0
    changed = []
    # `contains`: auch mit dem Kurzzeichen eines Unternehmens davor (`OM-O5T1`, Stufe 6) - ob es passt,
    # entscheidet `replace_number_prefix`.
    for ticket in Ticket.all_objects.filter(parent__contains=old).only("pk", "parent", "display_id"):
        parent = replace_number_prefix(ticket.parent, old, new)
        if parent == ticket.parent:
            continue
        ticket.parent = parent
        ticket.display_id = replace_number_prefix(ticket.display_id, old, new)
        changed.append(ticket)
    # `bulk_update` laesst `updated_at` stehen und schreibt keinen Verlauf - geaendert hat sich nur die Nummer.
    Ticket.all_objects.bulk_update(changed, ["parent", "display_id"], batch_size=500)
    return len(changed)


def move_under(ticket_id, parent: str) -> str | None:
    """
    Ein Ticket bekommt eine Nummer unter `parent` - die naechste dort (`{parent}T{n}`). Nur fuer das
    einmalige Umstellen (Tickets ohne Projekt ins Projekt „Support“); sonst bleibt eine Nummer, wie sie
    ist. Ohne `updated_at` und Verlauf. Rueckgabe: die neue Nummer, oder `None`, wenn sie schon passt.
    """
    ticket = Ticket.objects.filter(pk=ticket_id).only("pk", "parent", "display_id").first()
    if ticket is None or ticket.parent == parent:
        return None
    number = (Ticket.all_objects.filter(parent=parent).aggregate(m=Max("number"))["m"] or 0) + 1
    display = f"{parent}T{number}"
    Ticket.objects.filter(pk=ticket.pk).update(parent=parent, number=number, display_id=display)
    return display
