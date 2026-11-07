"""
Wer welche Mails sieht - eine Stelle fuer jeden Weg (API, CRM-Karte, Tickets, Suche).

Ein Konto sieht ein Postfach, wenn

1. es das Modul sieht und das Recht `mail.read` hat (Administratoren haben alle Rechte),
2. es in einer der Gruppen des Postfachs ist (`*` alle; leer: nur Administratoren) - Administratoren
   sehen jedes,
3. das Postfach einem Unternehmen gehoert, das das Konto gerade sieht (`visible_ids`), oder allen
   Unternehmen (`all_companies`).

Mails folgen ihrem Postfach. Senden braucht zusaetzlich `mail.send`.
"""

from __future__ import annotations

from django.db.models import Q
from ninja.errors import HttpError

from core.backend.database.companies import visible_ids
from core.backend.i18n import tr
from core.backend.registry.access import user_groups
from core.backend.registry.rights import has_right

from .models import Mailbox, Message

READ, SEND = "mail.read", "mail.send"
EVERYONE = "*"


def may_read(user) -> bool:
    return bool(getattr(user, "is_authenticated", False)) and has_right(user, READ)


def require_read(user) -> None:
    if not may_read(user):
        raise HttpError(403, tr("Mails lesen braucht das Recht „Mails lesen“."))


def require_send(user) -> None:
    require_read(user)
    if not has_right(user, SEND):
        raise HttpError(403, tr("Mails senden braucht das Recht „Mails senden“."))


def require_admin(user) -> None:
    if not getattr(user, "is_staff", False):
        raise HttpError(403, tr("Postfächer verwaltet nur ein Administrator."))


def visible_mailboxes(user):
    """Die Postfaecher, die dieses Konto lesen darf - leer ohne `mail.read`."""
    if not may_read(user):
        return Mailbox.objects.none()
    query = Mailbox.objects.filter(Q(all_companies=True) | Q(company_id__in=visible_ids(user)))
    if getattr(user, "is_staff", False):
        return query
    groups = user_groups(user)
    allowed = [m.pk for m in query.only("pk", "groups")
               if EVERYONE in (m.groups or []) or (groups & set(m.groups or []))]
    return Mailbox.objects.filter(pk__in=allowed)


def visible_messages(user):
    return Message.objects.filter(mailbox__in=visible_mailboxes(user))


def find_message(user, message_id) -> Message:
    try:
        message = visible_messages(user).select_related("mailbox").filter(pk=message_id).first()
    except (ValueError, TypeError):
        message = None
    if message is None:
        raise HttpError(404, tr("Diese Mail gibt es nicht."))
    return message
