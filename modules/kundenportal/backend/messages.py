"""Die Meldungen von Kunden-Portal auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "Portal-Zugänge verwaltet nur ein Administrator.": "Only an administrator can manage portal accounts.",
    "Diesen Zugang gibt es nicht.": "This access does not exist.",
    "Diese Organisation gibt es nicht.": "This organization does not exist.",
    "Dieser Zugang hat keine E-Mail-Adresse.": "This account has no email address.",
    "Die Einladung ging nicht hinaus - ist ein SMTP-Server eingestellt?": "The invitation could not be sent - is an SMTP server configured?",
    "Ihr Zugang gehört zu keiner Organisation mehr.": "Your account no longer belongs to an organization.",
    "Dieses Anliegen gibt es nicht.": "This request does not exist.",
    "Diesen Anhang gibt es nicht.": "This attachment does not exist.",
    "Die Kundenansicht öffnet nur, wer die Organisation im CRM sieht.":
        "Only those who can see the organization in the CRM can open the customer view.",
    # Rechte je Zugang (0.5)
    "Ihr Zugang kann hier nur lesen.": "Your access is read-only here.",
    "Zugänge verwaltet nur, wer es darf.": "Only those allowed to can manage accesses.",
    "„{name}“ muss wahr oder falsch sein.": "“{name}” must be true or false.",
    "Dieses Projekt gibt es nicht.": "This project does not exist.",
    "„projects“ ist „all“ oder eine Liste von Projekten.": "“projects” is “all” or a list of projects.",
    "„invoices“ ist „none“, „projects“ oder „all“.": "“invoices” is “none”, “projects” or “all”.",
    "Diesen Zugang verwaltet nur, wer mindestens dieselben Rechte hat.":
        "Only someone with at least the same rights can manage this access.",
    "Mehr Rechte, als Sie selbst haben, können Sie nicht vergeben.": "You cannot grant more rights than you have yourself.",
    "Der letzte Portal-Admin bleibt - erst einen anderen Zugang zum Admin machen.":
        "The last portal admin stays - make another access an admin first.",
    "Diese E-Mail-Adresse stimmt nicht.": "This email address is not valid.",
    "Für diese E-Mail-Adresse gibt es schon einen Zugang.": "There already is an access for this email address.",
    "„active“ muss wahr oder falsch sein.": "“active” must be true or false.",
    "Zu viele neue Zugänge in kurzer Zeit. Bitte später noch einmal.": "Too many new accesses in a short time. Please try again later.",
    "Diesen Zugang hat unser Team gesperrt - bitte wenden Sie sich an uns.": "Our team has locked this access - please contact us.",
    "Die E-Mail-Adresse fehlt - an sie geht die Einladung.": "The email address is missing - the invitation goes there.",
    "Den eigenen Zugang sperren Sie nicht selbst.": "You cannot lock your own access.",
    "Den eigenen Zugang löschen Sie nicht selbst.": "You cannot delete your own access.",
    "Für Ihren Zugang ist kein Projekt freigegeben, in dem Sie ein Anliegen anlegen können.":
        "No project is shared with your access in which you could open a request.",
    # Einladungslinks (0.5, Stufe 2)
    "Dieser Einladungslink gilt nicht (mehr). Bitte fragen Sie nach einem neuen.":
        "This invitation link is not valid (any more). Please ask for a new one.",
    "Diese Organisation hat schon {count} offene Einladungen. Bitte erst welche widerrufen.":
        "This organization already has {count} open invitations. Please revoke some first.",
    "Ihre Einladung zu {name}": "Your invitation to {name}",
    "Sie sind eingeladen, sich für {organization} einen Zugang zu {name} anzulegen. Mit diesem Link geht es los:":
        "You are invited to create an account for {organization} at {name}. Start with this link:",
    "Der Link gilt {days} Tage und nur einmal. Bewahren Sie ihn wie ein Passwort auf.":
        "The link is valid for {days} days and only once. Keep it like a password.",
    "Die E-Mail-Adresse fehlt.": "The email address is missing.",
    "Bitte geben Sie Ihren Namen an.": "Please enter your name.",
    "Das Passwort fehlt.": "The password is missing.",
    "Die beiden Passwörter stimmen nicht überein.": "The two passwords do not match.",
    "Für die Mail fehlt die E-Mail-Adresse.": "The email address for the mail is missing.",
    "Diese Einladung gibt es nicht.": "This invitation does not exist.",
    "Ein gesperrter Zugang bekommt keine Einladung.": "A locked access does not get an invitation.",
    "Die Einladung ging nicht hinaus. Bitte wenden Sie sich an unser Team.":
        "The invitation could not be sent. Please contact our team.",
    "Die Einladung ist eben erst hinausgegangen. Bitte später noch einmal.":
        "The invitation was just sent. Please try again later.",
    # Mails
    "Offen": "Open",
    "In Bearbeitung": "In progress",
    "Wartet auf Sie": "Waiting for you",
    "Erledigt": "Done",
    "Hallo {name},": "Hello {name},",
    "Guten Tag,": "Hello,",
    "zu Ihrem Anliegen {number} „{title}“ gibt es Neues: {what}.": "there is news on your request {number} “{title}”: {what}.",
    "Hier lesen und antworten Sie:": "Read and reply here:",
    "Hier geht es weiter:": "Continue here:",
    "Diese Benachrichtigung gibt es nicht.": "This notification does not exist.",
    "Neues Anliegen eines Kunden": "New request from a customer",
    "Antwort eines Kunden": "Reply from a customer",
    "Ein Kunde hat sein Anliegen storniert": "A customer cancelled their request",
    "Ein Kunde hat sein Anliegen als erledigt markiert": "A customer marked their request as done",
    "eine Antwort des Teams": "a reply from the team",
    "Status „{status}“": "status “{status}”",
    # Ansprechpartner im Portal (0.5)
    "Die Telefonnummer enthält Zeichen, die in keine Nummer gehören.": "The phone number contains characters that do not belong in a number.",
    "Die Telefonnummer ist so nicht zu wählen - bitte mit Ländervorwahl, etwa +49 30 1234567.":
        "This phone number cannot be dialled - please include the country code, e.g. +49 30 1234567.",
    "Die Angaben fehlen.": "The details are missing.",
    "„{name}“ muss Text sein.": "“{name}” must be text.",
    "„{name}“ ist zu lang.": "“{name}” is too long.",
    "„{name}“ enthält Steuerzeichen.": "“{name}” contains control characters.",
    "Für WhatsApp fehlt die Nummer.": "The number for WhatsApp is missing.",
    "Dieses Konto gibt es nicht.": "This account does not exist.",
    "Der Name fehlt.": "The name is missing.",
    "Den Ansprechpartner für alle Kunden stellt nur ein Administrator ein.":
        "Only an administrator can set the contact person for all customers.",
    "Den Ansprechpartner einer Organisation sieht nur, wer das CRM sieht.":
        "Only those who can see the CRM can see an organization's contact person.",
    "Den Ansprechpartner ändert nur, wer im CRM schreiben darf.":
        "Only those allowed to edit the CRM can change the contact person.",
    "Diese Einladung gilt für eine andere E-Mail-Adresse.": "This invitation is for a different email address.",
    "Diese Kundenansicht passt nicht zum gewählten Unternehmen.": "This customer view does not match the selected company.",
}

en.update({
    "{count} Portal-Zugänge": "{count} portal accounts",
})

# Eigene Daten mitnehmen (Kunden-Portal 0.5.0)
en.update({
    "In der Kundenansicht gibt es keine eigenen Daten.": "The customer view has no data of its own.",
    "Höchstens {limit} Exporte je Stunde. Bitte später noch einmal.": "At most {limit} exports per hour. Please try again later.",
    "Höchstens {limit} Downloads je Stunde. Bitte später noch einmal.": "At most {limit} downloads per hour. Please try again later.",
    "Zu viele Einträge in kurzer Zeit. Bitte später noch einmal.": "Too many entries in a short time. Please try again later.",
    "Höchstens {mb} MB an Dateien je Tag. Bitte morgen noch einmal.": "At most {mb} MB of files per day. Please try again tomorrow.",
    "Nicht im ZIP (zu groß oder nicht lesbar):": "Not in the ZIP (too large or not readable):",
    "Zugänge im Kunden-Portal": "Customer portal accesses",
    "Einladungen ins Kunden-Portal": "Invitations to the customer portal",
    "Eigene Ansprechpartner im Portal": "Own contact persons in the portal",
})

# Konto im Portal (Kunden-Portal 0.6): Benachrichtigungen, Aktivität, E-Mail ändern
en.update({
    "Nur für Zugänge zu diesem Portal.": "Only for accounts of this portal.",
    "Diese Anmeldung gibt es nicht.": "This sign-in does not exist.",
    "Das ist dieses Gerät - zum Abmelden hier „Abmelden“ wählen.": "This is this device - to sign out here, choose “Sign out”.",
    "Das ist schon Ihre Adresse.": "That already is your address.",
    "Zu viele Anfragen. Bitte in einer Stunde noch einmal.": "Too many requests. Please try again in an hour.",
    "Zu viele Versuche. Bitte in einer Stunde noch einmal.": "Too many attempts. Please try again in an hour.",
    "Zu viele Anfragen. Bitte in einigen Minuten noch einmal.": "Too many requests. Please try again in a few minutes.",
    "Gerade gehen keine Mails hinaus - bitte später noch einmal.": "No emails can be sent right now - please try again later.",
    "Der Link gilt nicht mehr - bitte die Änderung noch einmal anfordern.":
        "The link is no longer valid - please request the change again.",
    "Neue E-Mail-Adresse bestätigen - {name}": "Confirm your new email address - {name}",
    "Sie möchten Ihre E-Mail-Adresse im Portal von {name} auf diese Adresse ändern. Bitte bestätigen "
    "Sie das mit diesem Link - Sie müssen dafür im Portal angemeldet sein:":
        "You would like to change your email address in the {name} portal to this address. Please confirm "
        "with this link - you need to be signed in to the portal:",
    "Der Link gilt einmal und {hours} Stunden. Waren Sie das nicht, ignorieren Sie diese Mail.":
        "The link is valid once and for {hours} hours. If this was not you, ignore this email.",
    "Ihre E-Mail-Adresse wurde geändert - {name}": "Your email address was changed - {name}",
    "die E-Mail-Adresse Ihres Zugangs zum Portal von {name} ist jetzt {address}. Mails des Portals "
    "gehen ab sofort dorthin.":
        "the email address of your {name} portal account is now {address}. Portal emails go there from now on.",
    "Waren Sie das nicht, melden Sie sich bitte sofort bei uns.": "If this was not you, please contact us right away.",
})
