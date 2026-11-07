/**
 * Die Texte der Erweiterung n8n - auch Titel und Beschreibung ihrer Vorlagen
 * (`automationen.n8n.template.<modul>.<name>.…`) und was dort noch einzutragen ist (`….setup.…`).
 */
export const de = {
  'automationen.n8n.label': 'n8n',
  'automationen.n8n.description': 'Automationen laufen in n8n auf dem eigenen Server; bearbeitet werden sie dort.',
  'automationen.n8n.connection.n8n': 'n8n',
  'automationen.n8n.connection.url': 'Adresse von n8n',
  'automationen.n8n.connection.apiKey': 'API-Schlüssel',
  'automationen.n8n.connection.apiKey.open': 'In n8n anlegen',
  'automationen.n8n.connection.usedBy': 'Automationen',
  'automationen.n8n.settings.title': 'n8n',
  'automationen.n8n.settings.hint': 'Die WebSuite legt in n8n einmal einen Zugang „WebSuite“ an und spielt darüber die Vorlagen ein. Ereignisse gehen an die Webhooks der Workflows; n8n muss die WebSuite unter ihrer öffentlichen Adresse erreichen.',
  'automationen.n8n.settings.saved': 'Gespeichert.',
  'automationen.n8n.settings.open': 'n8n öffnen',
  'automationen.n8n.settings.credential': 'Zugang zur WebSuite in n8n',
  'automationen.n8n.settings.credentialYes': 'angelegt',
  'automationen.n8n.settings.credentialNo': 'wird beim ersten Hinzufügen angelegt',
  'automationen.n8n.found': 'Auf diesem Server gefunden: {label}',
  'automationen.n8n.found.hint': 'Frisch installiert: „Einrichten“ legt das Konto in n8n an und verbindet. Läuft es schon länger: „Verbinden“ mit einem API-Schlüssel aus n8n (Einstellungen → n8n API).',
  'automationen.n8n.found.setup': 'Einrichten',
  'automationen.n8n.found.connect': 'Verbinden',

  'automationen.n8n.setup.smtp': 'Mail-Zugang (SMTP)',
  'automationen.n8n.setup.text': 'Absender und Text der Mail',
  'automationen.n8n.setup.team': 'Adresse des Teams',

  'automationen.n8n.template.crm.neuer_lead_begruessen.title': 'Neuen Lead begrüßen',
  'automationen.n8n.template.crm.neuer_lead_begruessen.description': 'Schickt dem Ansprechpartner einer neuen Organisation (etwa aus einem Formular) eine Begrüßung per Mail.',
  'automationen.n8n.template.crm.lead_gewonnen.title': 'Lead gewonnen – Team benachrichtigen',
  'automationen.n8n.template.crm.lead_gewonnen.description': 'Wird eine Organisation Kunde, bekommt das Team eine Mail mit Name, Quelle, Ansprechpartner und Betreuer.',
  'automationen.n8n.template.crm.lead_ohne_kontakt.title': 'Lead 14 Tage ohne Kontakt – Erinnerung',
  'automationen.n8n.template.crm.lead_ohne_kontakt.description': 'Montags um 8 Uhr: Organisationen mit offenem Status, deren letzter Kontakt über 14 Tage her ist, bekommen eine Notiz in der Chronik.',
  'automationen.n8n.template.tickets.neues_ticket.title': 'Neues Ticket – Team benachrichtigen',
  'automationen.n8n.template.tickets.neues_ticket.description': 'Bei jedem neuen Ticket bekommt das Team eine Mail mit Nummer, Titel, Organisation und Priorität.',
  'automationen.n8n.template.tickets.ticket_ohne_antwort.title': 'Ticket zwei Tage ohne Antwort – Erinnerung',
  'automationen.n8n.template.tickets.ticket_ohne_antwort.description': 'Werktags um 9 Uhr: für jedes offene Ticket, das seit zwei Tagen niemand angefasst hat, eine Mail ans Team.'
};

export const en: Record<keyof typeof de, string> = {
  'automationen.n8n.label': 'n8n',
  'automationen.n8n.description': 'Automations run in n8n on your own server; that is where they are edited.',
  'automationen.n8n.connection.n8n': 'n8n',
  'automationen.n8n.connection.url': 'n8n address',
  'automationen.n8n.connection.apiKey': 'API key',
  'automationen.n8n.connection.apiKey.open': 'Create in n8n',
  'automationen.n8n.connection.usedBy': 'Automations',
  'automationen.n8n.settings.title': 'n8n',
  'automationen.n8n.settings.hint': 'WebSuite creates a “WebSuite” credential in n8n once and installs the templates through it. Events go to the workflows’ webhooks; n8n must reach WebSuite at its public address.',
  'automationen.n8n.settings.saved': 'Saved.',
  'automationen.n8n.settings.open': 'Open n8n',
  'automationen.n8n.settings.credential': 'WebSuite credential in n8n',
  'automationen.n8n.settings.credentialYes': 'created',
  'automationen.n8n.settings.credentialNo': 'created when the first template is added',
  'automationen.n8n.found': 'Found on this server: {label}',
  'automationen.n8n.found.hint': 'Freshly installed: “Set up” creates the n8n account and connects. Running for a while: “Connect” with an API key from n8n (Settings → n8n API).',
  'automationen.n8n.found.setup': 'Set up',
  'automationen.n8n.found.connect': 'Connect',

  'automationen.n8n.setup.smtp': 'mail account (SMTP)',
  'automationen.n8n.setup.text': 'sender and mail text',
  'automationen.n8n.setup.team': 'team address',

  'automationen.n8n.template.crm.neuer_lead_begruessen.title': 'Welcome new lead',
  'automationen.n8n.template.crm.neuer_lead_begruessen.description': 'Sends the contact person of a new organization (for example from a form) a welcome email.',
  'automationen.n8n.template.crm.lead_gewonnen.title': 'Lead won – notify the team',
  'automationen.n8n.template.crm.lead_gewonnen.description': 'When an organization becomes a customer, the team gets an email with name, source, contact and owner.',
  'automationen.n8n.template.crm.lead_ohne_kontakt.title': 'Lead without contact for 14 days – reminder',
  'automationen.n8n.template.crm.lead_ohne_kontakt.description': 'Mondays at 8 am: organizations with an open status last contacted more than 14 days ago get a note in their history.',
  'automationen.n8n.template.tickets.neues_ticket.title': 'New ticket – notify the team',
  'automationen.n8n.template.tickets.neues_ticket.description': 'For every new ticket the team gets an email with number, title, organization and priority.',
  'automationen.n8n.template.tickets.ticket_ohne_antwort.title': 'Ticket without reply for two days – reminder',
  'automationen.n8n.template.tickets.ticket_ohne_antwort.description': 'Weekdays at 9 am: an email to the team for every open ticket nobody has touched for two days.'
};
