"""
In welcher Sprache das Team einem Kunden schreibt (Ticket 0.7) - fuer Textbausteine und Mails.

Der Reihe nach:

1. die Sprache am **Kontakt** des Tickets im CRM (`Contact.language`);
2. die Sprache, die der **Portal-Zugang** des Kunden gewaehlt hat - der Zugang, der das Ticket anlegte,
   sonst der Zugang mit der Adresse des Kontakts;
3. sonst leer - es gilt, was gerade gilt (die Sprache des Unternehmens bzw. dessen, der schreibt).

Nur `de` und `en` (die Sprachen der App).
"""

from django.contrib.auth import get_user_model

from core.backend.i18n import LANGUAGES, chosen_language
from core.backend.platform.portal import is_portal


def ticket_language(ticket) -> str:
    from modules.crm.public import contact_language

    found = contact_language(ticket.contact_id) if ticket.contact_id else ""
    if found in LANGUAGES:
        return found
    if ticket.user_id and ticket.user is not None and is_portal(ticket.user):
        found = chosen_language(ticket.user) or ""
        if found:
            return found
    email = ticket.contact.email.strip() if ticket.contact_id and ticket.contact else ""
    if email and ticket.organization_id:
        # Nur ein Zugang derselben Organisation - eine gleiche Adresse anderswo zaehlt nicht.
        customer = get_user_model().objects.filter(
            email__iexact=email, is_active=True, portal_account__subject=str(ticket.organization_id)).first()
        found = (chosen_language(customer) or "") if customer else ""
    return found if found in LANGUAGES else ""
