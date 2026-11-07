/** Die Texte der Erweiterung „Tickets per Mail“ (`tickets.mail`). */
export const de = {
  'tickets.mail.label': 'Tickets per Mail',
  'tickets.mail.description': 'Mails an ein Support-Postfach werden Tickets, Antworten gehen als Mail hinaus.',
  'tickets.mail.target': 'Ticket',
  'tickets.mail.schedule': 'Antworten aus Tickets senden',
  'tickets.mail.settings.title': 'Tickets per Mail',
  'tickets.mail.settings.hint': 'Mails an diese Postfächer werden Tickets. Postfächer legt ein Administrator in der App Mail an.',
  'tickets.mail.settings.none': 'Noch kein Postfach - in der App Mail unter „Postfächer verwalten“ anlegen.',
  'tickets.mail.settings.saved': 'Gespeichert',
  'tickets.mail.settings.off': 'Abruf aus',
  'tickets.mail.settings.category': 'Kategorie neuer Tickets',
  'tickets.mail.settings.noCategory': 'Ohne Kategorie',
  'tickets.mail.hint': 'Antworten an den Kunden gehen per Mail an {to}.',
  'tickets.mail.state.pending': 'Letzte Antwort wartet auf den Versand.',
  'tickets.mail.state.sent': 'Letzte Antwort als Mail gesendet.',
  'tickets.mail.state.failed': 'Letzte Antwort nicht gesendet: {error}',
  'tickets.mail.state.refused': 'Letzte Antwort nicht gesendet: {error}'
};

export const en: Record<keyof typeof de, string> = {
  'tickets.mail.label': 'Tickets by mail',
  'tickets.mail.description': 'Mails to a support mailbox become tickets, replies go out as mail.',
  'tickets.mail.target': 'Ticket',
  'tickets.mail.schedule': 'Send replies from tickets',
  'tickets.mail.settings.title': 'Tickets by mail',
  'tickets.mail.settings.hint': 'Mails to these mailboxes become tickets. An administrator adds mailboxes in the Mail app.',
  'tickets.mail.settings.none': 'No mailbox yet - add one in the Mail app under “Manage mailboxes”.',
  'tickets.mail.settings.saved': 'Saved',
  'tickets.mail.settings.off': 'fetching off',
  'tickets.mail.settings.category': 'Category of new tickets',
  'tickets.mail.settings.noCategory': 'No category',
  'tickets.mail.hint': 'Replies to the customer go by mail to {to}.',
  'tickets.mail.state.pending': 'Last reply is waiting to be sent.',
  'tickets.mail.state.sent': 'Last reply sent as mail.',
  'tickets.mail.state.failed': 'Last reply not sent: {error}',
  'tickets.mail.state.refused': 'Last reply not sent: {error}'
};
