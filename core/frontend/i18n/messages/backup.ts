/**
 * Die Sicherung: herunterladen, einlesen, alles ersetzen.
 *
 * `{filename}` und `{username}` stehen in `replace.text` und `replace.typeToConfirm`
 * nur als Stelle, an der die Seite das hervorgehobene Element einsetzt.
 */
export const de = {
  'backup.table.userSettings': 'Einstellungen',
  'backup.table.moduleSettings': 'Moduleinstellungen',

  'backup.download.title': 'Sicherung herunterladen',
  'backup.download.description':
    'Alles, was zu diesem Konto gehört, in einer Datei, samt Aufnahmen. Die JSON-Fassung ist klein, enthält aber keine Aufnahmen.',
  'backup.download.files.one': 'Dazu {count} Datei',
  'backup.download.files.other': 'Dazu {count} Dateien',
  'backup.download.size': 'mit zusammen etwa {size}',
  'backup.download.noFiles': 'Keine Aufnahmen.',
  'backup.download.zip': 'Als ZIP herunterladen',
  'backup.download.json': 'Nur Metadaten (JSON)',

  'backup.import.title': 'Sicherung einlesen',
  'backup.import.description':
    'Hinzufügen ergänzt, was in der Datei steht, und löscht nichts. Ersetzen löscht zuerst alles.',
  'backup.import.reading': 'Liest ein…',
  'backup.import.merge': 'Hinzufügen',
  'backup.import.replaceAll': 'Alles ersetzen…',
  'backup.import.failed': 'Die Sicherung konnte nicht eingelesen werden.',
  'backup.import.done': 'Sicherung eingelesen.',
  'backup.import.empty': 'Die Datei enthielt keine Zeilen.',

  'backup.replace.title': 'Alle Daten ersetzen',
  'backup.replace.text':
    'Jedes Skript, jeder Fortschritt und jede Aufnahme dieses Kontos wird gelöscht und durch den Inhalt von {filename} ersetzt. Das lässt sich nicht zurücknehmen.',
  'backup.replace.typeToConfirm': 'Tippe {username}, um zu bestätigen',
  'backup.replace.why': 'Ein getippter Name statt eines Häkchens: hier vernichtet ein Fehlklick alles.',
  'backup.replace.confirm': 'Ersetzen'
};

export const en: Record<keyof typeof de, string> = {
  'backup.table.userSettings': 'settings',
  'backup.table.moduleSettings': 'module settings',

  'backup.download.title': 'Download backup',
  'backup.download.description':
    'Everything that belongs to this account in one file, recordings included. The JSON version is small but has no recordings.',
  'backup.download.files.one': 'Plus {count} file',
  'backup.download.files.other': 'Plus {count} files',
  'backup.download.size': 'totalling about {size}',
  'backup.download.noFiles': 'No recordings.',
  'backup.download.zip': 'Download as ZIP',
  'backup.download.json': 'Metadata only (JSON)',

  'backup.import.title': 'Restore backup',
  'backup.import.description':
    'Add keeps everything and adds what is in the file. Replace deletes everything first.',
  'backup.import.reading': 'Reading…',
  'backup.import.merge': 'Add',
  'backup.import.replaceAll': 'Replace everything…',
  'backup.import.failed': 'The backup could not be read.',
  'backup.import.done': 'Backup restored.',
  'backup.import.empty': 'The file contained no rows.',

  'backup.replace.title': 'Replace all data',
  'backup.replace.text':
    'Every script, all progress and every recording of this account will be deleted and replaced with the contents of {filename}. This cannot be undone.',
  'backup.replace.typeToConfirm': 'Type {username} to confirm',
  'backup.replace.why': 'A typed name instead of a checkbox: here one wrong click destroys everything.',
  'backup.replace.confirm': 'Replace'
};
