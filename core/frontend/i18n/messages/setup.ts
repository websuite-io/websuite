/** Die Einrichtung beim ersten Start: Sprache, Lizenz, fertig. */
export const de = {
  'setup.title': 'Einrichtung',
  'setup.step': 'Schritt {current} von {total}',
  'setup.language.title': 'Willkommen bei {brand}',
  'setup.language.text': 'Wähle die Sprache der Oberfläche. Ändern lässt sie sich später unter Einstellungen → Mein Konto → Sprache.',
  'setup.license.title': 'Lizenz',
  'setup.license.agree': 'Ich habe die Lizenz gelesen und bin mit den Bedingungen einverstanden.',
  'setup.license.accept': 'Zustimmen und weiter',
  'setup.license.failed': 'Nicht bestätigt',
  'setup.done.title': 'Fertig',
  'setup.done.text': 'Die Lizenz ist bestätigt. {brand} ist bereit.',
  'setup.done.open': 'Zur Übersicht',
  'setup.pending.title': 'Dieser Server wird noch eingerichtet',
  'setup.pending.text': 'Ein Administrator muss die Einrichtung abschließen. Danach geht es hier weiter.'
};

export const en: Record<keyof typeof de, string> = {
  'setup.title': 'Setup',
  'setup.step': 'Step {current} of {total}',
  'setup.language.title': 'Welcome to {brand}',
  'setup.language.text': 'Choose the language of the interface. You can change it later under Settings → My account → Language.',
  'setup.license.title': 'License',
  'setup.license.agree': 'I have read the license and agree to its terms.',
  'setup.license.accept': 'Agree and continue',
  'setup.license.failed': 'Not accepted',
  'setup.done.title': 'Done',
  'setup.done.text': 'The license is accepted. {brand} is ready.',
  'setup.done.open': 'Go to overview',
  'setup.pending.title': 'This server is still being set up',
  'setup.pending.text': 'An administrator has to finish the setup. You can continue here afterwards.'
};
