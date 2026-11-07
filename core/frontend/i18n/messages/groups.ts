/** Gruppen und Konten - Einstellungen → Gruppen. */
export const de = {
  'groups.loadFailed': 'Gruppen nicht geladen: {error}',
  'groups.notChanged': 'Nicht geändert',
  'groups.title': 'Gruppen',
  'groups.description':
    'Welche Module eine Gruppe sehen darf, steht unter Module → Freigabe. Ohne Freigabe gilt ein Modul für alle.',
  'groups.newPlaceholder': 'Neue Gruppe, z. B. Vertrieb',
  'groups.newLabel': 'Name der neuen Gruppe',
  'groups.create': 'Anlegen',
  'groups.created': 'Gruppe „{name}“ angelegt',
  'groups.empty': 'Noch keine Gruppen.',
  'groups.members.one': '{count} Konto',
  'groups.members.other': '{count} Konten',
  'groups.deleteLabel': 'Gruppe {name} löschen',
  'groups.delete.title': 'Gruppe „{name}“ löschen?',
  'groups.delete.text':
    'Die Konten bleiben. Module, die nur für diese Gruppe freigegeben waren, gelten danach wieder für alle.',
  'groups.deleted': 'Gruppe „{name}“ gelöscht',

  'groups.accounts.title': 'Konten',
  'groups.accounts.description':
    'Konten aus {oidc} bekommen ihre Gruppen bei jeder Anmeldung von dort und werden dort geändert.',
  'groups.admin': 'Administrator',
  'groups.noGroup': 'keine Gruppe',
  'groups.account.title': 'Gruppen von {name}',
  'groups.account.saved': 'Gruppen von {name} gespeichert',
  'groups.rights.button': 'Rechte',
  'groups.rights.title': 'Rechte: {name}',
  'groups.rights.none': 'Noch kein Modul hat Rechte angemeldet.',
  'groups.rights.saved': 'Rechte von {name} gespeichert',
  'groups.rights.all': 'alle Rechte',
  'groups.account.createFirst': 'Erst eine Gruppe anlegen.',
  // Das Recht des Core (`core.export`) - Beschriftung `<modul>.rights.<rest>` wie die der Module.
  'core.rights.export': 'Daten exportieren (Sicherung, Dateien, API-Schlüssel, MCP)'
};

export const en: Record<keyof typeof de, string> = {
  'groups.loadFailed': 'Couldn’t load groups: {error}',
  'groups.notChanged': 'Not changed',
  'groups.title': 'Groups',
  'groups.description':
    'Which modules a group may see is set under Modules → Access. Without access rules, a module is for everyone.',
  'groups.newPlaceholder': 'New group, e.g. Sales',
  'groups.newLabel': 'Name of the new group',
  'groups.create': 'Create',
  'groups.created': 'Group “{name}” created',
  'groups.empty': 'No groups yet.',
  'groups.members.one': '{count} account',
  'groups.members.other': '{count} accounts',
  'groups.deleteLabel': 'Delete group {name}',
  'groups.delete.title': 'Delete group “{name}”?',
  'groups.delete.text':
    'The accounts stay. Modules that were only shared with this group are for everyone again afterwards.',
  'groups.deleted': 'Group “{name}” deleted',

  'groups.accounts.title': 'Accounts',
  'groups.accounts.description':
    'Accounts from {oidc} get their groups from there on every sign-in and are changed there.',
  'groups.admin': 'Administrator',
  'groups.noGroup': 'no group',
  'groups.account.title': 'Groups of {name}',
  'groups.account.saved': 'Groups of {name} saved',
  'groups.rights.button': 'Rights',
  'groups.rights.title': 'Rights: {name}',
  'groups.rights.none': 'No module has registered rights yet.',
  'groups.rights.saved': 'Rights of {name} saved',
  'groups.rights.all': 'all rights',
  'groups.account.createFirst': 'Create a group first.',
  'core.rights.export': 'Export data (backup, files, API keys, MCP)'
};
