"""Die Meldungen von Skript auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Aufnahme nicht gefunden.": "Recording not found.",
    "Die Datei ist größer als {limit} MB.": "The file is larger than {limit} MB.",
    "Die Aufnahme ist größer als {limit} MB.": "The recording is larger than {limit} MB.",
    "Datei fehlt auf der Platte.": "The file is missing on disk.",
    "Abschnitt nicht gefunden.": "Section not found.",
    # Pruefungen und Anbindungen
    "Kein Skript mit der id {script_id}. Erst scripts_list aufrufen.": "No script with the id {script_id}. Call scripts_list first.",
    "Kein Abschnitt mit der id {section_id}.": "No section with the id {section_id}.",
    "{name} muss Text sein.": "{name} must be text.",
    "{name} darf nicht leer sein.": "{name} must not be empty.",
    "kind muss eines von {value} sein.": "kind must be one of {value}.",
    "sections muss eine nicht leere Liste sein.": "sections must be a non-empty list.",
    "Nichts zu ändern - title, goal, text oder outcome angeben.": "Nothing to change - give title, goal, text or outcome.",
    "Beide Abschnitte müssen zum selben Skript gehören.": "Both sections must belong to the same script.",
    "Ein Abschnitt kann nicht auf sich selbst zeigen.": "A section cannot point to itself.",
    "Unbekannter Zweig.": "Unknown branch.",
    "Nichts zu ändern - label oder outcome angeben.": "Nothing to change - give label or outcome.",
    "{name} fehlt.": "{name} is missing.",
    "sections[{index}] muss ein Objekt sein.": "sections[{index}] must be an object.",
    "Der Schlüssel {key} kommt zweimal vor.": "The key {key} occurs twice.",
    "branches[{index}] muss ein Objekt sein.": "branches[{index}] must be an object.",
    "branches[{index}]: from/to muss auf einen key aus sections zeigen.": "branches[{index}]: from/to must point to a key from sections.",
}

en.update({
    "{count} Skripte": "{count} scripts",
})

# 1.0: Lernstand des Teams, Platz der Aufnahmen
en.update({
    "Tage als ganze Zahl.": "Days as a whole number.",
    "Zwischen 0 und {max} Tagen.": "Between 0 and {max} days.",
    "{count} Aufnahmen gelöscht": "{count} recordings deleted",
})

en.update({
    "Noch zu früh am Tag": "Still too early in the day",
    "{count} Erinnerungen": "{count} reminders",
})

# Was eine Sicherung eingespielt hat (Zaehler in den Einstellungen)
en.update({
    "Skripte": "Scripts",
    "Abschnitte": "Sections",
    "Zweige": "Branches",
    "Offene Antworten": "Open answers",
    "Fortschritt": "Progress",
    "Versuche": "Attempts",
    "Aufnahmen": "Recordings",
    "Versionen": "Versions",
    "Vortragsläufe": "Delivery runs",
    "Durchgänge": "Runs",
    "Stand je Skript": "Progress per script",
    "Fremde Zeilen übersprungen": "Foreign rows skipped",
})
