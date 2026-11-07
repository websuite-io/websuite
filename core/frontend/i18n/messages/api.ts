/** Schnittstellen: MCP für Claude, die API, Schlüssel. */
export const de = {
  'api.loadFailed': 'Schnittstellen konnten nicht geladen werden: {error}',
  'api.none': 'Keine Schnittstelle eingeschaltet – MCP und API-Schlüssel unter Einstellungen → Module und Apps.',
  'api.copy': 'Kopieren',
  'api.copyFailed': 'Kopieren ging nicht - bitte von Hand markieren.',
  'api.never': 'nie',
  'api.keyPlaceholder': '<SCHLÜSSEL>',
  'api.scope.write': 'Lesen und schreiben',
  'api.scope.read': 'Nur lesen',


  'api.api.description':
    'Dieselbe Schnittstelle, die die App selbst benutzt – für eigene Skripte und Automationen. Konto, Passwort, Sicherung und Schlüssel sind damit nicht erreichbar.',
  'api.address': 'Adresse',
  'api.example': 'Beispiel',

  'api.keys.title': 'Schlüssel',
  'api.keys.description':
    'Ein Schlüssel wird genau einmal angezeigt. Wer ihn hat, handelt in deinem Namen – also wie ein Passwort behandeln.',
  'api.keys.created.title': 'Schlüssel „{name}“ angelegt – jetzt kopieren',
  'api.keys.created.text': 'Er wird nicht noch einmal angezeigt. Der Befehl für Claude Code oben enthält ihn schon.',
  'api.keys.name': 'Name',
  'api.keys.namePlaceholder': 'z. B. Claude Code am MacBook',
  'api.keys.scope': 'Berechtigung',
  'api.keys.create': 'Schlüssel anlegen',
  'api.keys.meta': 'angelegt {created} · zuletzt benutzt {used}',
  'api.keys.empty': 'Noch keine Schlüssel.',
  'api.keys.revoke.title': 'Schlüssel „{name}“ widerrufen',
  'api.keys.revoke.text': 'Alles, was diesen Schlüssel benutzt, verliert sofort den Zugriff.',
  'api.keys.revoke.action': 'Widerrufen'
};

export const en: Record<keyof typeof de, string> = {
  'api.loadFailed': 'Couldn’t load interfaces: {error}',
  'api.none': 'No interface switched on – MCP and API keys under Settings → Modules and apps.',
  'api.copy': 'Copy',
  'api.copyFailed': 'Couldn’t copy - please select it by hand.',
  'api.never': 'never',
  'api.keyPlaceholder': '<KEY>',
  'api.scope.write': 'Read and write',
  'api.scope.read': 'Read only',


  'api.api.description':
    'The same interface the app itself uses – for your own scripts and automations. Account, password, backup and keys aren’t reachable through it.',
  'api.address': 'Address',
  'api.example': 'Example',

  'api.keys.title': 'Keys',
  'api.keys.description':
    'A key is shown exactly once. Whoever has it acts in your name – so treat it like a password.',
  'api.keys.created.title': 'Key “{name}” created – copy it now',
  'api.keys.created.text': 'It won’t be shown again. The Claude Code command above already contains it.',
  'api.keys.name': 'Name',
  'api.keys.namePlaceholder': 'e.g. Claude Code on MacBook',
  'api.keys.scope': 'Permission',
  'api.keys.create': 'Create key',
  'api.keys.meta': 'created {created} · last used {used}',
  'api.keys.empty': 'No keys yet.',
  'api.keys.revoke.title': 'Revoke key “{name}”',
  'api.keys.revoke.text': 'Everything that uses this key loses access immediately.',
  'api.keys.revoke.action': 'Revoke'
};
