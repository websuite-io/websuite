"""Die Meldungen von Kampagnen auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Zu viele Einsendungen - bitte später noch einmal.": "Too many submissions - please try again later.",
    "Formulare verwaltet nur ein Administrator.": "Only an administrator can manage forms.",
    "Dieses Formular gibt es nicht.": "This form does not exist.",
    "Unbekannte Adresse.": "Unknown address.",
    "Die Einsendung ist zu gross.": "The submission is too large.",
    "Die Signatur passt nicht – stimmt das Geheimnis in OpnForm?": "The signature does not match – is the secret in OpnForm correct?",
    "Die Einsendung ist kein JSON-Objekt.": "The submission is not a JSON object.",
    "Das Formular braucht einen Namen.": "The form needs a name.",
    "'mapping' muss Rolle → Feldname sein.": "'mapping' must be role → field name.",
    "Die Einsendung ist kein JSON.": "The submission is not JSON.",
}

en.update({
    "{forms} Formulare, {count} Einsendungen": "{forms} forms, {count} submissions",
    "{count} Einsendungen": "{count} submissions",
    "1 Einsendung": "1 submission",
})
