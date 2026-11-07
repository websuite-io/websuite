"""
Was Mail zur Suche in der Kopfzeile beiträgt (Mail 0.2, Core 1.3.8 `register_search`).

Unterhaltungen nach Betreff und Absender (Adresse oder Name) - nur aus Postfächern, die das Konto lesen
darf (`access.visible_messages`: Recht `mail.read`, Gruppen und Unternehmen des Postfachs; derselbe Weg
wie der Eingang). Ohne `mail.read` keine Treffer. Je Unterhaltung ein Treffer, die neueste Mail zuerst;
der Text der Mails wird nicht durchsucht (dafür gibt es die Suche im Eingang).
"""

from __future__ import annotations

from django.db.models import Q

from . import access

#: So viele Mails sieht die Suche höchstens an, um daraus `limit` Unterhaltungen zu machen.
SCAN = 50


def search(user, text: str, limit: int) -> list[dict]:
    text = (text or "").strip()[:100]
    if not text:
        return []
    condition = Q(subject__icontains=text) | Q(from_addr__icontains=text) | Q(from_name__icontains=text)
    found = (access.visible_messages(user).filter(condition).select_related("mailbox")
             .only("id", "subject", "from_name", "from_addr", "thread_key", "mailbox_id", "mailbox__label", "date")
             .order_by("-date", "-created_at")[:SCAN])
    hits, seen = [], set()
    for message in found:
        key = (message.mailbox_id, message.thread_key)
        if key in seen:
            continue
        seen.add(key)
        sender = message.from_name or message.from_addr
        hits.append({"title": message.subject or sender, "kind": "mail.search.thread",
                     "href": f"/mail/thread/{message.pk}",
                     "detail": " · ".join(p for p in (sender, message.mailbox.label) if p)})
        if len(hits) >= limit:
            break
    return hits
