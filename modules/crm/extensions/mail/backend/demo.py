"""
Demo-Daten von `crm.mail`: Mails von Kontakten der Kunden ins Postfach der Demo (`mail`), zugeordnet
an ihre Organisation - so zeigt die Seite einer Organisation ihren Mail-Verlauf.
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.i18n import tr_later
from modules.crm.public import Contact
from modules.mail.public import ingest_raw, link_message, raw_mail

from .assign import TARGET

TEXTS = [
    ("Rückfrage zum Angebot", "Hallo,\n\nkönnen wir die Lieferung auf Dezember verschieben?\n\nViele Grüße"),
    ("Termin nächste Woche", "Guten Tag,\n\npasst Ihnen Dienstag um 10 Uhr für die Abstimmung?\n\nBeste Grüße"),
    ("Rechnung Oktober", "Hallo,\n\nanbei unsere Bestellnummer für die Rechnung: 4711-2026.\n\nDanke!"),
    ("Neue Ansprechpartnerin", "Guten Tag,\n\nab November ist Frau Lehmann für Sie zuständig.\n\nFreundliche Grüße"),
]


def create(context) -> dict:
    mailbox_id = (context.results.get("mail") or {}).get("mailbox_id")
    organizations = [o for o in (context.results.get("crm") or {}).get("organizations", []) if o["contact_ids"]]
    if not mailbox_id or not organizations:
        return {"summary": tr_later("{count} Mails von Kunden", count=0)}
    count = 0
    for index, org in enumerate(organizations[: len(TEXTS) * 2]):
        contact = Contact.objects.filter(pk=org["contact_ids"][0]).exclude(email="").first()
        if contact is None:
            continue
        subject, text = TEXTS[index % len(TEXTS)]
        name = f"{contact.first_name} {contact.last_name}".strip()
        raw = raw_mail(contact.email, name, subject, text, context.now - timedelta(days=index + 1, hours=index))
        summary = ingest_raw(mailbox_id, raw)
        if summary:
            link_message(summary["id"], TARGET, org["id"], label=org["name"], auto=True)
            count += 1
    return {"summary": tr_later("{count} Mails von Kunden", count=count)}


def clear(context) -> None:
    """Nichts eigenes - die Mails loescht Mail mit seinem Postfach."""
