/**
 * Die Texte der Erweiterung Activepieces - auch Titel und Beschreibung ihrer Vorlagen
 * (`automationen.activepieces.template.<modul>.<name>.…`) und was dort noch einzutragen ist (`….setup.…`).
 */
export const de = {
  'automationen.activepieces.label': 'Activepieces',
  'automationen.activepieces.description': 'Automationen laufen in Activepieces auf dem eigenen Server; bearbeitet werden sie dort.',
  'automationen.activepieces.connection.activepieces': 'Activepieces',
  'automationen.activepieces.connection.url': 'Adresse von Activepieces',
  'automationen.activepieces.connection.email': 'E-Mail des Kontos',
  'automationen.activepieces.connection.password': 'Passwort',
  'automationen.activepieces.connection.usedBy': 'Automationen',
  'automationen.activepieces.settings.title': 'Activepieces',
  'automationen.activepieces.settings.hint': 'Die WebSuite meldet sich mit dem Konto der Verbindung an, legt dort einmal eine Verbindung „WebSuite“ an und spielt die Vorlagen als Flows in dessen Projekt ein. Ereignisse gehen an die Webhooks der Flows; Activepieces muss die WebSuite unter ihrer öffentlichen Adresse erreichen.',
  'automationen.activepieces.settings.saved': 'Gespeichert.',
  'automationen.activepieces.settings.open': 'Activepieces öffnen',
  'automationen.activepieces.settings.credential': 'Zugang zur WebSuite in Activepieces',
  'automationen.activepieces.settings.credentialYes': 'angelegt',
  'automationen.activepieces.settings.credentialNo': 'wird beim ersten Hinzufügen angelegt',
  'automationen.activepieces.found': 'Auf diesem Server gefunden: {label}',
  'automationen.activepieces.found.hint': 'Frisch installiert: „Einrichten“ legt das erste Konto in Activepieces an und verbindet. Läuft es schon länger: „Verbinden“ mit E-Mail und Passwort eines Kontos dort.',
  'automationen.activepieces.found.setup': 'Einrichten',
  'automationen.activepieces.found.connect': 'Verbinden',

  'automationen.activepieces.setup.smtp': 'SMTP-Verbindung im Mail-Schritt',
  'automationen.activepieces.setup.text': 'Absender und Text der Mail',
  'automationen.activepieces.setup.team': 'Adresse des Teams',

  'automationen.activepieces.template.crm.neuer_lead_begruessen.title': 'Neuen Lead begrüßen',
  'automationen.activepieces.template.crm.neuer_lead_begruessen.description': 'Schickt dem Ansprechpartner einer neuen Organisation (etwa aus einem Formular) eine Begrüßung per Mail.',
  'automationen.activepieces.template.crm.lead_gewonnen.title': 'Lead gewonnen – Team benachrichtigen',
  'automationen.activepieces.template.crm.lead_gewonnen.description': 'Wird eine Organisation Kunde, bekommt das Team eine Mail mit Name, Quelle, Ansprechpartner und Betreuer.',
  'automationen.activepieces.template.crm.lead_ohne_kontakt.title': 'Lead 14 Tage ohne Kontakt – Erinnerung',
  'automationen.activepieces.template.crm.lead_ohne_kontakt.description': 'Montags um 8 Uhr: Organisationen mit offenem Status, deren letzter Kontakt über 14 Tage her ist, bekommen eine Notiz in der Chronik.',
  'automationen.activepieces.template.tickets.neues_ticket.title': 'Neues Ticket – Team benachrichtigen',
  'automationen.activepieces.template.tickets.neues_ticket.description': 'Bei jedem neuen Ticket bekommt das Team eine Mail mit Nummer, Titel, Organisation und Priorität.',
  'automationen.activepieces.template.tickets.ticket_ohne_antwort.title': 'Ticket zwei Tage ohne Antwort – Erinnerung',
  'automationen.activepieces.template.tickets.ticket_ohne_antwort.description': 'Werktags um 9 Uhr: für jedes offene Ticket, das seit zwei Tagen niemand angefasst hat, eine Mail ans Team.'
};

export const en: Record<keyof typeof de, string> = {
  'automationen.activepieces.label': 'Activepieces',
  'automationen.activepieces.description': 'Automations run in Activepieces on your own server; that is where they are edited.',
  'automationen.activepieces.connection.activepieces': 'Activepieces',
  'automationen.activepieces.connection.url': 'Activepieces address',
  'automationen.activepieces.connection.email': 'Account email',
  'automationen.activepieces.connection.password': 'Password',
  'automationen.activepieces.connection.usedBy': 'Automations',
  'automationen.activepieces.settings.title': 'Activepieces',
  'automationen.activepieces.settings.hint': 'WebSuite signs in with the connection’s account, creates a “WebSuite” connection there once and installs the templates as flows in its project. Events go to the flows’ webhooks; Activepieces must reach WebSuite at its public address.',
  'automationen.activepieces.settings.saved': 'Saved.',
  'automationen.activepieces.settings.open': 'Open Activepieces',
  'automationen.activepieces.settings.credential': 'WebSuite connection in Activepieces',
  'automationen.activepieces.settings.credentialYes': 'created',
  'automationen.activepieces.settings.credentialNo': 'created when the first template is added',
  'automationen.activepieces.found': 'Found on this server: {label}',
  'automationen.activepieces.found.hint': 'Freshly installed: “Set up” creates the first Activepieces account and connects. Running for a while: “Connect” with the email and password of an account there.',
  'automationen.activepieces.found.setup': 'Set up',
  'automationen.activepieces.found.connect': 'Connect',

  'automationen.activepieces.setup.smtp': 'SMTP connection in the mail step',
  'automationen.activepieces.setup.text': 'sender and mail text',
  'automationen.activepieces.setup.team': 'team address',

  'automationen.activepieces.template.crm.neuer_lead_begruessen.title': 'Welcome new lead',
  'automationen.activepieces.template.crm.neuer_lead_begruessen.description': 'Sends the contact person of a new organization (for example from a form) a welcome email.',
  'automationen.activepieces.template.crm.lead_gewonnen.title': 'Lead won – notify the team',
  'automationen.activepieces.template.crm.lead_gewonnen.description': 'When an organization becomes a customer, the team gets an email with name, source, contact and owner.',
  'automationen.activepieces.template.crm.lead_ohne_kontakt.title': 'Lead without contact for 14 days – reminder',
  'automationen.activepieces.template.crm.lead_ohne_kontakt.description': 'Mondays at 8 am: organizations with an open status last contacted more than 14 days ago get a note in their history.',
  'automationen.activepieces.template.tickets.neues_ticket.title': 'New ticket – notify the team',
  'automationen.activepieces.template.tickets.neues_ticket.description': 'For every new ticket the team gets an email with number, title, organization and priority.',
  'automationen.activepieces.template.tickets.ticket_ohne_antwort.title': 'Ticket without reply for two days – reminder',
  'automationen.activepieces.template.tickets.ticket_ohne_antwort.description': 'Weekdays at 9 am: an email to the team for every open ticket nobody has touched for two days.'
};
