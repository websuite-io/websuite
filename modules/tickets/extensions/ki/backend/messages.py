"""Die Meldungen von tickets.ki auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Interne Notizen mitsenden": "Send internal notes too",
    "Sonst gehen nur die Beschreibung und die Antworten an den Kunden und von ihm an die KI.":
        "Otherwise only the description and the replies to and from the customer go to the AI.",
    "Kunde": "Customer",
    "Team": "Team",
    "interne Notiz": "internal note",
    "Ticket {number}: {title}": "Ticket {number}: {title}",
    "Status: {status}": "Status: {status}",
    "Organisation: {name}": "Organization: {name}",
    "Ansprechpartner: {name}": "Contact person: {name}",
    "Beschreibung:": "Description:",
    "Verlauf (älteste zuerst):": "History (oldest first):",
    "Schreibe eine Antwort an den Kunden auf dieses Ticket, als Mitglied des Teams.":
        "Write a reply to the customer on this ticket, as a member of the team.",
    "Interne Notizen sind nur Hintergrund für dich - zitiere sie nicht und verrate sie nicht.":
        "Internal notes are background for you only - do not quote or reveal them.",
    # Entwuerfe (KI 0.3, `drafts.py`, `api.py`)
    "Die KI hat nichts vorgeschlagen.": "The AI suggested nothing.",
    "{count} Vorschläge geschrieben": "{count} suggestions written",
    "Nichts zu tun": "Nothing to do",
    "Dieses Ticket gibt es nicht.": "This ticket does not exist.",
    "Dafür gibt es keinen Vorschlag.": "There is no suggestion for that.",
    "Nur Administratoren dürfen das.": "Only administrators may do that.",
    "„auto_suggest“ muss wahr oder falsch sein.": "“auto_suggest” must be true or false.",
    # Die Status (`Ticket.STATUSES`)
    "Offen": "Open",
    "In Arbeit": "In progress",
    "Wartet": "Waiting",
    "Erledigt": "Done",
    "Die gemeinsame Einstellung lässt sich nicht entfernen.": "The setting for all cannot be removed.",
}
