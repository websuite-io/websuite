/**
 * Bausteine der Oberfläche (`design/`, `design/ui/`) und die Meldungen der
 * API-Schicht (`api/`), die ein Nutzer zu sehen bekommt.
 */
export const de = {
  'ui.openNamed': '{name} öffnen',
  'ui.openNamedExternal': '{name} öffnen (neues Fenster)',
  'ui.openInWindow': 'Im Fenster öffnen',
  'ui.openInWindowNamed': '{name} im Fenster öffnen',
  'ui.sidebar.toggle': 'Seitenleiste ein- oder ausblenden',
  'ui.colorField.reset': '{label} zurücksetzen',
  'ui.files.attach': 'Datei anhängen',
  'ui.files.open': '{name} öffnen',
  'ui.files.download': '{name} herunterladen',
  'ui.files.remove': '{name} entfernen',
  'ui.files.tooLarge': 'Eine Datei ist zu groß (höchstens {size} MB) und wurde weggelassen.',
  'ui.files.tooMany': 'Höchstens {count} Dateien auf einmal.',

  'ui.accent.orange': 'Orange',
  'ui.accent.blue': 'Blau',
  'ui.accent.green': 'Grün',
  'ui.accent.violet': 'Violett',
  'ui.accent.rose': 'Rosé',
  'ui.accent.neutral': 'Neutral',

  'ui.api.offline': 'Keine Verbindung zum Server.',
  'ui.api.unavailable': 'Der Server ist gerade nicht erreichbar.',
  'ui.api.notUnique': 'Kein eindeutiger Treffer',
  'ui.api.signUpDisabled': 'Konten richtet die Administration ein.'
};

export const en: Record<keyof typeof de, string> = {
  'ui.openNamed': 'Open {name}',
  'ui.openNamedExternal': 'Open {name} (new window)',
  'ui.openInWindow': 'Open in window',
  'ui.openInWindowNamed': 'Open {name} in a window',
  'ui.sidebar.toggle': 'Toggle sidebar',
  'ui.colorField.reset': 'Reset {label}',
  'ui.files.attach': 'Attach file',
  'ui.files.open': 'Open {name}',
  'ui.files.download': 'Download {name}',
  'ui.files.remove': 'Remove {name}',
  'ui.files.tooLarge': 'A file is too large (at most {size} MB) and was left out.',
  'ui.files.tooMany': 'At most {count} files at once.',

  'ui.accent.orange': 'Orange',
  'ui.accent.blue': 'Blue',
  'ui.accent.green': 'Green',
  'ui.accent.violet': 'Violet',
  'ui.accent.rose': 'Rose',
  'ui.accent.neutral': 'Neutral',

  'ui.api.offline': 'No connection to the server.',
  'ui.api.unavailable': "The server can't be reached right now.",
  'ui.api.notUnique': 'No unique match',
  'ui.api.signUpDisabled': 'Accounts are set up by your administrator.'
};
