/** API-Schlüssel (Erweiterung `core.api_keys`). Die Texte des Abschnitts (`api.*`) teilt sie mit MCP im Core. */
export const de = {
  'core.api_keys.description': 'Eigene Skripte, Claude Code und andere Programme greifen mit einem Schlüssel auf die API zu',
  'core.api_keys.paused': 'ruht',
  'core.api_keys.pausedHint': 'Gilt nicht, solange dir das Recht „Daten exportieren“ fehlt',
  'core.api_keys.noRight': 'Schlüssel anlegen braucht das Recht „Daten exportieren“'
};

export const en: Record<keyof typeof de, string> = {
  'core.api_keys.description': 'Your own scripts, Claude Code and other programs use a key to reach the API',
  'core.api_keys.paused': 'paused',
  'core.api_keys.pausedHint': 'Not valid while you lack the right to export data',
  'core.api_keys.noRight': 'Creating keys needs the right to export data'
};
