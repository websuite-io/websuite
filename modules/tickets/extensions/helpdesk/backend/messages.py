"""Die Meldungen von tickets.helpdesk auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Die Anbindung an den Helpdesk richtet nur ein Administrator ein.": "Only an administrator can set up the Helpdesk integration.",
    "Diese Verbindung gibt es nicht.": "This connection does not exist.",
    "Erst eine Verbindung wählen.": "Choose a connection first.",
    "Ein Abgleich läuft gerade.": "A sync is running right now.",
    "Der Helpdesk ist nicht eingerichtet.": "The Helpdesk is not set up.",
    "Dieses Ticket gibt es nicht.": "This ticket does not exist.",
    # Pruefungen und Anbindungen
    "API-Schlüssel oder Geheimnis fehlt in der Verbindung.": "API key or secret is missing in the connection.",
    "Der Helpdesk lehnt den Zugang ab – API-Schlüssel und Rechte des Benutzers prüfen.": "The Helpdesk rejects the access – check the API key and the user's rights.",
    "Im Helpdesk nicht gefunden – ist Helpdesk auf dieser Adresse installiert?": "Not found in the Helpdesk – is Helpdesk installed at this address?",
    "Der Helpdesk antwortet mit {status_code}: {value}": "The Helpdesk answers with {status_code}: {value}",
    "Der Helpdesk nimmt die Datei nicht an ({status_code}): {value}": "The Helpdesk does not accept the file ({status_code}): {value}",
    "Die Datei liegt nicht auf dem Helpdesk.": "The file is not on the Helpdesk.",
    "Datei im Helpdesk nicht lesbar ({status_code}).": "File in the Helpdesk not readable ({status_code}).",
    "Helpdesk nicht erreichbar: {error}": "Helpdesk cannot be reached: {error}",
    "Der Helpdesk antwortet nicht mit JSON – stimmt die Adresse?": "The Helpdesk does not answer with JSON – is the address correct?",
    "Keine Verbindung zum Helpdesk gewählt.": "No connection to the Helpdesk chosen.",
    "Das Ticket im Helpdesk fehlt noch.": "The ticket in the Helpdesk is still missing.",
    "Die Nachricht zu diesem Anhang ist noch nicht im Helpdesk.": "The message for this attachment is not in the Helpdesk yet.",
    "{key} ist eine Zahl.": "{key} is a number.",
    # Je Unternehmen (Core 1.3.5, Stufe 6)
    "Der Abgleich ist gescheitert.": "The sync failed.",
    "Diese Organisation passt nicht zu diesem Unternehmen.": "This organization does not fit this company.",
    "Dieses Unternehmen gibt es nicht.": "This company does not exist.",
}

# Ticket 0.6
en.update({
    "{number} wartet noch auf den Abgleich mit dem Helpdesk - danach dort zusammenführen.": "{number} is still waiting to sync with the helpdesk - merge it there afterwards.",
})
