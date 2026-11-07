/** Die Texte der Erweiterung „Erkennung auf dem Gerät“ (`scripts.whisper`). */
export const de = {
  'scripts.whisper.label': 'Erkennung auf dem Gerät',
  'scripts.whisper.description': 'Spracherkennung mit Whisper auf diesem Rechner, ohne Server.',
  'scripts.whisper.tiny': 'Klein – schnell, ungenauer (~40 MB)',
  'scripts.whisper.base': 'Mittel – empfohlen (~80 MB)',
  'scripts.whisper.small': 'Groß – genau, langsam (~250 MB)'
};

export const en: Record<keyof typeof de, string> = {
  'scripts.whisper.label': 'On-device recognition',
  'scripts.whisper.description': 'Speech recognition with Whisper on this computer, without a server.',
  'scripts.whisper.tiny': 'Small – fast, less accurate (~40 MB)',
  'scripts.whisper.base': 'Medium – recommended (~80 MB)',
  'scripts.whisper.small': 'Large – accurate, slow (~250 MB)'
};
