/** App-Vorlagen der Module: eine App auf dem Server installieren und ihr erstes Konto anlegen. */
export const de = {
  'appTemplates.install': '{name} installieren',
  'appTemplates.install.hint': 'Der Server installiert {name}, unter einer eigenen Adresse. Das dauert einige Minuten; den Fortschritt zeigt auch das Aufgaben-Center.',
  'appTemplates.installing': '{name} wird auf dem Server installiert …',
  'appTemplates.installed': '{name} ist installiert.',
  'appTemplates.started': 'Installation gestartet.',
  'appTemplates.hardware.title': 'Trotzdem installieren',
  'appTemplates.hardware.description': 'Der Server hat weniger Arbeitsspeicher oder Platz, als {name} braucht. Die App kann langsam laufen oder andere Apps bremsen.',
  'appTemplates.hardware.confirm': 'Trotzdem installieren',
  'appTemplates.account.title': '{name} einrichten',
  'appTemplates.account.hint': 'Mit diesen Daten melden Sie sich in {name} an. {brand} legt damit das erste Konto an und verbindet sich.',
  'appTemplates.account.email': 'E-Mail',
  'appTemplates.account.password': 'Passwort',
  'appTemplates.account.passwordHint': 'Mindestens 8 Zeichen, mit Großbuchstabe und Ziffer.',
  'appTemplates.account.submit': 'Einrichten',
  'appTemplates.account.done': '{name} ist eingerichtet und verbunden.'
};

export const en: Record<keyof typeof de, string> = {
  'appTemplates.install': 'Install {name}',
  'appTemplates.install.hint': 'The server installs {name}, at its own address. This takes a few minutes; the task centre shows the progress too.',
  'appTemplates.installing': 'Installing {name} on the server …',
  'appTemplates.installed': '{name} is installed.',
  'appTemplates.started': 'Installation started.',
  'appTemplates.hardware.title': 'Install anyway',
  'appTemplates.hardware.description': 'The server has less memory or disk space than {name} needs. The app may run slowly or slow down other apps.',
  'appTemplates.hardware.confirm': 'Install anyway',
  'appTemplates.account.title': 'Set up {name}',
  'appTemplates.account.hint': 'You sign in to {name} with these details. {brand} creates the first account with them and connects.',
  'appTemplates.account.email': 'Email',
  'appTemplates.account.password': 'Password',
  'appTemplates.account.passwordHint': 'At least 8 characters, with an uppercase letter and a digit.',
  'appTemplates.account.submit': 'Set up',
  'appTemplates.account.done': '{name} is set up and connected.'
};
