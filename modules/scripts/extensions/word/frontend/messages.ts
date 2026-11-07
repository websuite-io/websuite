/** Die Texte der Erweiterung „Word“ (`scripts.word`). */
export const de = {
  'scripts.word.err.tooLarge': 'Die Datei ist größer als {mb} MB. Bitte Bilder entfernen und erneut speichern.',
  'scripts.word.err.oldFormat': 'Das ist noch das alte Word-Format. Bitte in Word als .docx speichern.',
  'scripts.word.err.unreadable': 'Die Datei konnte nicht gelesen werden. Ist es wirklich eine .docx-Datei?',
  'scripts.word.err.noDocument': 'In der Datei steckt kein Word-Dokument. Bitte in Word als .docx speichern.',
  'scripts.word.err.damaged': 'Das Word-Dokument ist beschädigt und konnte nicht gelesen werden.',
  'scripts.word.err.empty': 'Das Word-Dokument ist leer.',
  'scripts.word.label': 'Word',
  'scripts.word.description': 'Skripte aus Word-Dateien (.docx) einlesen und als Word-Datei exportieren.',
  'scripts.word.export': 'Word (.docx)'
};

export const en: Record<keyof typeof de, string> = {
  'scripts.word.err.tooLarge': 'The file is larger than {mb} MB. Please remove images and save again.',
  'scripts.word.err.oldFormat': 'This is the old Word format. Please save it as .docx in Word.',
  'scripts.word.err.unreadable': 'The file could not be read. Is it really a .docx file?',
  'scripts.word.err.noDocument': 'The file contains no Word document. Please save it as .docx in Word.',
  'scripts.word.err.damaged': 'The Word document is damaged and could not be read.',
  'scripts.word.err.empty': 'The Word document is empty.',
  'scripts.word.label': 'Word',
  'scripts.word.description': 'Read scripts from Word files (.docx) and export them as Word files.',
  'scripts.word.export': 'Word (.docx)'
};
