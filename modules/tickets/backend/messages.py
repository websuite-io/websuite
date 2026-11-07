"""Die Meldungen von Tickets auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Die Fristen legt ein Administrator fest.": "An administrator sets the deadlines.",
    "Die gemeinsamen Fristen lassen sich nicht entfernen.": "The deadlines for all cannot be removed.",
    "Dieses Ticket gibt es nicht.": "This ticket does not exist.",
    "Diesen Eintrag gibt es an diesem Ticket nicht.": "This entry does not exist on this ticket.",
    "Diesen Anhang gibt es nicht.": "This attachment does not exist.",
    "Nur wer ihn hochgeladen hat, darf ihn entfernen.": "Only whoever uploaded it may remove it.",
    "Formulare verwaltet nur ein Administrator.": "Only an administrator can manage forms.",
    "Dieses Formular gibt es nicht.": "This form does not exist.",
    "Unbekannte Adresse.": "Unknown address.",
    "Zu viele Einsendungen - bitte später noch einmal.": "Too many submissions - please try again later.",
    "Im CRM: {label} - nicht bestätigt, bitte von Hand zuordnen.": "In the CRM: {label} - not confirmed, please assign by hand.",
    "Die Einsendung ist zu gross.": "The submission is too large.",
    "Die Signatur passt nicht – stimmt das Geheimnis im Formular?": "The signature does not match – is the secret in the form correct?",
    "Die Einsendung ist kein JSON-Objekt.": "The submission is not a JSON object.",
    "Das Formular braucht einen Namen.": "The form needs a name.",
    "Unbekannte Priorität.": "Unknown priority.",
    "Die Einsendung ist kein JSON.": "The submission is not JSON.",
    # Pruefungen und Anbindungen
    "Der Kommentar ist leer.": "The comment is empty.",
    "Der Eintrag gehört zu einem anderen Ticket.": "The entry belongs to a different ticket.",
    "Höchstens {max_files} Dateien je Eintrag.": "At most {max_files} files per entry.",
    "Die Datei ist zu gross (höchstens {mb} MB).": "The file is too large (at most {mb} MB).",
    "Die Datei ist leer.": "The file is empty.",
    "{name} muss Text sein.": "{name} must be text.",
    "Ein Ticket {value} gibt es nicht. Erst tickets_list aufrufen.": "There is no ticket {value}. Call tickets_list first.",
    "Kein Konto namens {username}.": "No account named {username}.",
    "priority muss eines von {value} sein.": "priority must be one of {value}.",
    "{name} fehlt.": "{name} is missing.",
    "status muss eines von {value} sein.": "status must be one of {value}.",
    "Diese Organisation gibt es nicht. Erst crm_search aufrufen.": "This organization does not exist. Call crm_search first.",
    "Keine freie Ticketnummer gefunden.": "No free ticket number found.",
    "Die Fristen fehlen.": "The deadlines are missing.",
    "Die Fristen sind falsch angegeben.": "The deadlines are given incorrectly.",
    "Eine Frist ist eine Zahl von Minuten, höchstens ein Jahr.": "A deadline is a number of minutes, at most one year.",
    "Die Einsendung hat weder Nachricht noch Betreff noch E-Mail.": "The submission has neither message nor subject nor email.",
    "Bitte einen Betreff angeben.": "Please enter a subject.",
    "Ein erledigtes Anliegen lässt sich nicht mehr stornieren.": "A completed request can no longer be cancelled.",
    "Unbekannter Status {status}.": "Unknown status {status}.",
    'Diese Organisation gehört zu einem anderen Unternehmen.': 'This organization belongs to a different company.',
    'Das Unternehmen lässt sich nicht ändern.': 'The company cannot be changed.',
}

en.update({
    "{count} Tickets": "{count} tickets",
})

# Support im Team (Ticket 0.6)
en.update({
    "Beginn und Ende als Uhrzeit (08:00), der Beginn vor dem Ende.": "Start and end as a time (08:00), the start before the end.",
    "Danach lesen andere Kunden den Verlauf im Portal - bitte eigens bestätigen.": "Afterwards other customers read the history in the portal - please confirm separately.",
    "Die Arbeitstage sind falsch angegeben.": "The working days are given incorrectly.",
    "Die Geschäftszeiten sind falsch angegeben.": "The business hours are given incorrectly.",
    "Die Kategorien sind falsch angegeben.": "The categories are given incorrectly.",
    "Die Regeln sind falsch angegeben.": "The rules are given incorrectly.",
    "Die Textbausteine sind falsch angegeben.": "The canned replies are given incorrectly.",
    "Die Tickets gehören zu verschiedenen Organisationen - der Verlauf des einen Kunden käme zum anderen.": "The tickets belong to different organizations - one customer's history would reach the other.",
    "Die Tickets gehören zu verschiedenen Unternehmen.": "The tickets belong to different companies.",
    "Die gemeinsamen Einstellungen lassen sich nicht entfernen.": "The settings for all cannot be removed.",
    "Diese Kategorie gibt es nicht.": "This category does not exist.",
    "Diese Warteschlange gibt es nicht.": "This queue does not exist.",
    "Diese Zeitzone gibt es nicht.": "This time zone does not exist.",
    "Diesen Textbaustein gibt es nicht.": "This canned reply does not exist.",
    "Ein Feiertag ist ein Tag wie 2026-12-25 - nicht {value}.": "A holiday is a day like 2026-12-25 - not {value}.",
    "Ein Kürzel ist kurz (a-z, 0-9) und kommt nur einmal vor.": "A shortcut is short (a-z, 0-9) and occurs only once.",
    "Ein Textbaustein hat höchstens {n} Zeichen.": "A canned reply has at most {n} characters.",
    "Ein Ticket lässt sich nicht mit sich selbst zusammenführen.": "A ticket cannot be merged with itself.",
    "Eine Regel nennt eine Kategorie und eine Warteschlange aus der Liste.": "A rule names a category and a queue from the list.",
    "Eine Warteschlange ist eine Gruppe - diese gibt es nicht: {names}.": "A queue is a group - these do not exist: {names}.",
    "Eines der Tickets gibt es nicht mehr - vielleicht wurde es eben zusammengeführt.": "One of the tickets no longer exists - perhaps it was just merged.",
    "Feiertage als Liste von Tagen, höchstens {n}.": "Holidays as a list of days, at most {n}.",
    "Höchstens {n} Einträge je Liste.": "At most {n} entries per list.",
    "Jede Kategorie braucht einen eigenen Schlüssel (a-z, 0-9) und einen Namen.": "Every category needs its own key (a-z, 0-9) and a name.",
    "Jeder Textbaustein braucht einen Namen und einen Text.": "Every canned reply needs a name and a text.",
    "Nur für das Team.": "For the team only.",
    "Textbausteine als Liste, höchstens {n}.": "Canned replies as a list, at most {n}.",
    "Zu viele Zusammenführungen in kurzer Zeit - bitte später noch einmal.": "Too many merges in a short time - please try again later.",
    "Zusammenführen bitte bestätigen.": "Please confirm the merge.",
    "Zuständig kann nur jemand aus dem Team des Unternehmens sein.": "Only someone from the company's team can be assigned.",
    "{number} kommt aus einem anderen System ({source}) - dort zusammenführen.": "{number} comes from another system ({source}) - merge it there.",
})

en.update({
    "Die Zusatzfelder des doppelten Tickets gehen verloren - bitte eigens bestätigen.": "The custom fields of the duplicate ticket are lost - please confirm separately.",
})

en.update({
    # Ticket 0.7: Aufteilen, Zuteilen, Textbausteine
    "Bitte mindestens einen Kommentar wählen.": "Please choose at least one comment.",
    "Höchstens {n} Einträge auf einmal.": "At most {n} entries at once.",
    "{number} kommt aus einem anderen System ({source}) - dort aufteilen.":
        "{number} comes from another system ({source}) - split it there.",
    "Nur Kommentare lassen sich in ein neues Ticket nehmen.": "Only comments can be moved to a new ticket.",
    "Dieses Ticket gibt es nicht mehr.": "This ticket no longer exists.",
    "Ein Kommentar ist inzwischen nicht mehr an diesem Ticket - bitte neu laden.":
        "A comment is no longer on this ticket - please reload.",
    "Zu oft aufgeteilt in kurzer Zeit - bitte später noch einmal.": "Split too often in a short time - please try again later.",
    "Reihum geht nur in einer Warteschlange aus der Liste.": "Round robin only works in a queue from the list.",
})
