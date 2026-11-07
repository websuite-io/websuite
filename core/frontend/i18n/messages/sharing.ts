/** Teilen mit Gruppen (Core 1.3.8): der Dialog „Teilen“ an einer Zeile (`platform/sharing/`). */
export const de = {
  'sharing.button': 'Teilen',
  'sharing.title': '„{name}“ teilen',
  'sharing.hint': 'Mitglieder der gewählten Gruppen sehen den Eintrag; mit „Bearbeiten“ ändern sie ihn auch. Löschen und Teilen bleiben bei Ihnen.',
  'sharing.noGroups': 'Sie sind in keiner Gruppe. Gruppen legt ein Administrator unter Einstellungen → Gruppen an.',
  'sharing.groups': 'Gruppen',
  'sharing.level': 'Freigabe für {group}',
  'sharing.none': 'Nicht geteilt',
  'sharing.read': 'Lesen',
  'sharing.write': 'Bearbeiten',
  'sharing.saved': 'Freigabe gespeichert.',
  'sharing.notSaved': 'Freigabe nicht gespeichert.',
  'sharing.loadFailed': 'Die Freigabe ließ sich nicht laden.',
  'sharing.sharedBy': 'Geteilt von {owner}',
  'sharing.sharedReadOnly': 'Geteilt von {owner} – nur lesen',
  'sharing.sharedWith': 'Geteilt mit {groups}'
};

export const en: Record<keyof typeof de, string> = {
  'sharing.button': 'Share',
  'sharing.title': 'Share “{name}”',
  'sharing.hint': 'Members of the chosen groups see the entry; with “Edit” they can change it too. Deleting and sharing stay with you.',
  'sharing.noGroups': 'You are not in any group. An administrator creates groups under Settings → Groups.',
  'sharing.groups': 'Groups',
  'sharing.level': 'Access for {group}',
  'sharing.none': 'Not shared',
  'sharing.read': 'Read',
  'sharing.write': 'Edit',
  'sharing.saved': 'Sharing saved.',
  'sharing.notSaved': 'Sharing not saved.',
  'sharing.loadFailed': 'Sharing could not be loaded.',
  'sharing.sharedBy': 'Shared by {owner}',
  'sharing.sharedReadOnly': 'Shared by {owner} – read only',
  'sharing.sharedWith': 'Shared with {groups}'
};
