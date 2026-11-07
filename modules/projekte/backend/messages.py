"""Die Meldungen von Projekte auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    # Pruefungen und Anbindungen
    "{name} muss Text sein.": "{name} must be text.",
    "Kein Konto namens {username}.": "No account named {username}.",
    "Ein Projekt {value} gibt es nicht. Erst projekte_list aufrufen.": "There is no project {value}. Call projekte_list first.",
    "Status {status} gibt es nicht: {statuses}.": "Status {status} does not exist: {statuses}.",
    "Diese Aufgabe gibt es nicht. Erst projekte_get aufrufen.": "This task does not exist. Call projekte_get first.",
    "{name} fehlt.": "{name} is missing.",
    "Keine freie Projektnummer gefunden.": "No free project number found.",
    "Der Meilenstein gehört zu einem anderen Projekt.": "The milestone belongs to a different project.",
    # Nummern Stufe 2 (CRM 0.7)
    "Dieses Produkt gibt es nicht.": "This product does not exist.",
    "Die Projektnummern wurden am {at} schon umgestellt.": "The project numbers were already converted on {at}.",
    "Noch einmal nur mit --erneut.": "Run again only with --erneut.",
    "{total} Projekte · neue Nummer: {changed} · unverändert: {unchanged}":
        "{total} projects · new number: {changed} · unchanged: {unchanged}",
    "… und {count} weitere": "… and {count} more",
    "Produkt aus den Leistungen: {count} Projekte": "Product from services: {count} projects",
    "Probe - nichts gespeichert.": "Trial run - nothing saved.",
    "Umgestellt.": "Converted.",
    'Diese Organisation gehört zu einem anderen Unternehmen.': 'This organization belongs to a different company.',
    'Diese Organisation gibt es nicht. Erst crm_search aufrufen.': 'This organization does not exist. Call crm_search first.',
    'Das Unternehmen lässt sich nicht ändern.': 'The company cannot be changed.',
}

en.update({
    "{projects} Projekte, {support} Support-Projekte": "{projects} projects, {support} support projects",
})

# Projekt 0.8: Aufgaben, Kommentare, Vorlagen
en.update({
    "Kein Konto namens {username} im Team.": "No team account named {username}.",
    "{name} als Datum JJJJ-MM-TT.": "{name} as a date YYYY-MM-DD.",
    "Diese Vorlage gibt es nicht. Erst projekte_templates aufrufen.": "This template does not exist. Call projekte_templates first.",
    "Verantwortlich ist nur jemand aus dem Team des Unternehmens.": "Only a member of the company's team can be responsible.",
    "Zuständig ist nur jemand aus dem Team des Unternehmens.": "Only a member of the company's team can be assigned.",
    "Diesen Status gibt es nicht.": "This status does not exist.",
    "Eine Vorlage ist eine Liste von Meilensteinen.": "A template is a list of milestones.",
    "Höchstens {count} Meilensteine je Vorlage.": "At most {count} milestones per template.",
    "Höchstens {count} Aufgaben je Vorlage.": "At most {count} tasks per template.",
    "Diese Aufgabe gibt es nicht.": "This task does not exist.",
    "Dieses Projekt gibt es nicht.": "This project does not exist.",
    "Diese Organisation gibt es nicht.": "This organization does not exist.",
    "Diese Vorlage gibt es nicht.": "This template does not exist.",
    "Diesen Kommentar gibt es nicht.": "This comment does not exist.",
    "Der Kommentar ist leer.": "The comment is empty.",
    "Ein Kommentar hat höchstens {count} Zeichen.": "A comment has at most {count} characters.",
    "Nur wer ihn geschrieben hat, löscht einen Kommentar.": "Only its author can delete a comment.",
    # Projekt 0.9: Anhaenge, Meldungen, Import.
    "Höchstens {max_files} Dateien je Aufgabe.": "At most {max_files} files per task.",
    "Die Datei ist zu gross (höchstens {mb} MB).": "The file is too large (at most {mb} MB).",
    "Die Datei ist leer.": "The file is empty.",
    "Diese Datei gibt es nicht mehr.": "This file no longer exists.",
    "Höchstens {count} Dateien auf einmal.": "At most {count} files at once.",
    "Diesen Anhang gibt es nicht.": "This attachment does not exist.",
    "Nur wer ihn hochgeladen hat, darf ihn entfernen.": "Only the person who uploaded it can remove it.",
    "Nur für das Team.": "For the team only.",
    "Unbekannter Status {status}.": "Unknown status {status}.",
    "{label}: Datum nicht lesbar - bitte 2026-10-30 oder 30.10.2026.": "{label}: date not readable - please use 2026-10-30 or 30.10.2026.",
    "Im Portal: bitte ja oder nein.": "In portal: please yes or no.",
    "Kein Projekt {project}.": "No project {project}.",
    "Mehrere Projekte heissen {project} - bitte die Kennung nehmen.": "Several projects are named {project} - please use the ID.",
    "Kein Konto namens {username} im Team dieses Projekts.": "No account named {username} in this project's team.",
    "Der Titel der Aufgabe fehlt.": "The task title is missing.",
    "Das Projekt fehlt.": "The project is missing.",
    "Beginn": "Start",
    "Frist": "Due date",
    "Dieses Produkt gibt es nicht.": "This product does not exist.",
})
