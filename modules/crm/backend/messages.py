"""Die Meldungen von CRM auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Vor- oder Nachname fehlt.": "First or last name is missing.",
    "Unbekannter Status {status}.": "Unknown status {status}.",
    "Telefonnummer nicht lesbar - bitte mit Vorwahl, z. B. +49 30 1234567 oder 030 1234567.": "Phone number not readable - please include the area code, e.g. +49 30 1234567 or 030 1234567.",
    # Pruefungen und Anbindungen
    "{name} muss Text sein.": "{name} must be text.",
    "{label} mit der id {pk} gibt es nicht. Erst crm_search aufrufen.": "There is no {label} with the id {pk}. Call crm_search first.",
    "Unbekannter Status. Erlaubt: {value}": "Unknown status. Allowed: {value}",
    "kind muss eines von {value} sein.": "kind must be one of {value}.",
    "{name} fehlt.": "{name} is missing.",
    "Kein Konto namens {username}.": "No account named {username}.",
    "Der Ansprechpartner gehört zu einer anderen Organisation.": "The contact person belongs to a different organization.",
    "Weder Name noch E-Mail im Formular.": "Neither name nor email in the form.",
    "Diesen Lead gibt es nicht.": "This lead does not exist.",
    "Ungueltiger Modulname {module}.": "Invalid module name {module}.",
    "Die Nummern wurden am {at} schon umgestellt.": "The numbers were already converted on {at}.",
    # Uebernahmen aus dem Spiegel (Nummern Stufe 4, `takeover.py`)
    "Neu: {created} · aktualisiert: {updated} · unverändert: {unchanged} · übersprungen: {skipped}": "New: {created} · updated: {updated} · unchanged: {unchanged} · skipped: {skipped}",
    "Neu": "New",
    "Aktualisiert": "Updated",
    "… und {count} weitere": "… and {count} more",
    "  Nicht übernommen: {row} - {reason}": "  Not imported: {row} - {reason}",
    "  Über den Namen zugeordnet: {row} - {name} → {organization}": "  Matched by name: {row} - {name} → {organization}",
    "  Spalte nicht übernommen: {column} ({count} Zeilen)": "  Column not imported: {column} ({count} rows)",
    "Der NocoDB-Spiegel des CRM ist aus - erst die Erweiterung {name} einschalten.": "The CRM's NocoDB mirror is off - switch on the extension {name} first.",
    # Mehrere Unternehmen (CRM 0.8, `states.py`)
    "Die Kundenkartei ist gemeinsam (shared) oder getrennt (separate).": "The customer file is shared or separate.",
    "Die Kundenkartei stellt nur ein Administrator ein.": "Only an administrator sets the customer file.",
    "Diese Organisation gibt es nicht.": "This organization does not exist.",
    "Dieses Konto gibt es nicht.": "This account does not exist.",
    "Eine Organisation bleibt in dem Unternehmen, in dem sie angelegt wurde.": "An organization stays in the company it was created in.",
}

en.update({
    "{count} Organisationen, davon {customers} Kunden": "{count} organizations, {customers} of them customers",
})

# CRM 0.8 - Dubletten, Zusammenfuehren, Import, Wiedervorlagen
en.update({
    "Organisationen als Liste, jede einmal.": "Organizations as a list, each once.",
    "Eine Organisation lässt sich nicht mit sich selbst zusammenführen.": "An organization cannot be merged with itself.",
    "Zusammenführen bitte bestätigen.": "Please confirm the merge.",
    "Die Wahl je Feld ist ungültig.": "The choice per field is invalid.",
    "Zu viele Zusammenführungen in kurzer Zeit - bitte später noch einmal.": "Too many merges in a short time - please try again later.",
    "{count} Erinnerungen": "{count} reminders",
    "Noch zu früh am Tag": "Still too early in the day",
    "{label}: Telefonnummer nicht lesbar - bitte mit Vorwahl, z. B. +49 30 1234567.": "{label}: phone number not readable - please include the area code, e.g. +49 30 1234567.",
    "Name der Organisation oder der Person fehlt.": "Name of the organization or person is missing.",
    "Telefon der Organisation": "Phone of the organization",
    "Telefon": "Phone",
    "E-Mail-Adresse ungültig: {value}": "Invalid email address: {value}",
    "due_at als Datum oder Zeitpunkt (2026-11-03 oder 2026-11-03T10:00).": "due_at as a date or time (2026-11-03 or 2026-11-03T10:00).",
    "Mindestens eine zweite Organisation wählen.": "Choose at least a second organization.",
    "Höchstens {max} Organisationen auf einmal.": "At most {max} organizations at once.",
    "Bei getrennter Kundenkartei nur Organisationen desselben Unternehmens.": "With separate customer files, only organizations of the same company.",
    "Unbekanntes Feld {field}.": "Unknown field {field}.",
    "Die Wahl für {field} gehört zu keiner der Organisationen.": "The choice for {field} belongs to none of the organizations.",
    "Der Stand eines anderen Unternehmens lässt sich nicht übernehmen.": "The state of another company cannot be taken over.",
    "Die Wiedervorlage braucht einen Titel.": "The follow-up needs a title.",
    "Der Kontakt gehört zu einer anderen Organisation.": "The contact belongs to a different organization.",
    # Funde aus dem Review von CRM 0.8
    "Zuständig kann nur jemand aus dem Team des Unternehmens sein.": "Only a member of the company's team can be responsible.",
    "Zusammenführen geht nicht - dir fehlen Rechte an: {what}.": "Merging is not possible - you lack rights to: {what}.",
    "Zugänge im Kunden-Portal sehen danach alles der zusammengeführten Organisation - bitte eigens bestätigen.": "Customer portal accesses will afterwards see everything of the merged organization - please confirm separately.",
    "Beim Zusammenführen ginge etwas verloren: {what} - bitte eigens bestätigen.": "Merging would lose something: {what} - please confirm separately.",
    "Eine der Organisationen gibt es nicht mehr - sie wurde inzwischen zusammengeführt oder gelöscht. Bitte die Liste neu laden.": "One of the organizations no longer exists - it has been merged or deleted in the meantime. Please reload the list.",
    "Zu viele Anfragen in kurzer Zeit - bitte später noch einmal.": "Too many requests in a short time - please try again later.",
})
