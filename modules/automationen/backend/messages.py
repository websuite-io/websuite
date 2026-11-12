"""Die Meldungen von Automationen auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Diese Regel hat in der letzten Stunde schon {count} Mails verschickt – die nächsten warten.":
        "This rule already sent {count} emails in the last hour – the next ones wait.",
    "An {address} gingen heute schon {count} Mails dieser Regel.": "{address} already received {count} emails from this rule today.",
    "Automationen richtet nur ein Administrator ein.": "Only an administrator can set up automations.",
    "Das Programm {name} ist nicht eingeschaltet.": "The program {name} is not switched on.",
    "Diese Vorlage gibt es nicht.": "This template does not exist.",
    "Die Vorlage braucht {value}.": "The template needs {value}.",
    "Diese Vorlage ist schon eingespielt.": "This template is already installed.",
    "Das Programm ist noch nicht verbunden (Einstellungen).": "The program is not connected yet (settings).",
    "Diese Automation gibt es nicht.": "This automation does not exist.",
    "Die Vorlage gibt es nicht mehr.": "The template no longer exists.",
    "Die Automation ist schon auf dem neuesten Stand.": "The automation is already up to date.",
    "{name} kann Vorlagen nicht aktualisieren.": "{name} cannot update templates.",
    "Das Abonnement liess sich nicht anlegen: {error}": "The subscription could not be created: {error}",
    "Regeln richtet nur ein Administrator ein.": "Only an administrator can set up rules.",
    "Diese Regel gibt es nicht.": "This rule does not exist.",
    # Pruefungen und Anbindungen
    "Das Programm {name} ist schon angemeldet.": "The program {name} is already registered.",
    "{where}: {key} ist eine Liste von Namen.": "{where}: {key} is a list of names.",
    "Unbekannte Aktion.": "Unknown action.",
    "Die Regel braucht einen Namen.": "The rule needs a name.",
    "Angelegt von einem Konto, das kein aktiver Administrator mehr ist – die Regel ist ausgeschaltet. Ein Administrator prüft sie und speichert sie neu.": "Created by an account that is no longer an active administrator – the rule is switched off. An administrator checks it and saves it again.",
    "Bitte ein Ereignis wählen.": "Please choose an event.",
    "Unbekannter Auslöser.": "Unknown trigger.",
    "Die Mail braucht Empfänger und Betreff.": "The email needs recipients and a subject.",
    "Kein Empfänger mit Mailadresse.": "No recipient with an email address.",
    "Das Werkzeug gibt es nicht (Modul aus?).": "This tool does not exist (module off?).",
    "Wer die Regel angelegt hat, darf das Modul nicht (mehr) nutzen.": "Whoever created the rule may not use the module (any more).",
    "Die Uhrzeit hat die Form 08:30.": "The time has the form 08:30.",
    "Bitte mindestens einen Wochentag wählen.": "Please choose at least one weekday.",
    "Ein Argument passt nicht: {error}": "An argument does not fit: {error}",
    "Bitte ein Werkzeug wählen.": "Please choose a tool.",
    "Es fehlt: {missing}.": "Missing: {missing}.",
    "{name} schaltet dort nichts.": "{name} does not switch anything there.",
    "Eine Regel braucht ein Konto, das sie angelegt hat.": "A rule needs an account that created it.",
    "Diese Regel gibt es nicht mehr.": "This rule no longer exists.",
}

en.update({
    "{count} Regeln (aus)": "{count} rules (off)",
})
