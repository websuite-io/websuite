/** Die Texte der Erweiterung „KI-Coach“ (`scripts.coach`). */
export const de = {
  'scripts.coach.label': 'KI-Coach',
  'scripts.coach.description': 'Rückmeldung der KI nach einem gesprochenen Durchgang.',
  'scripts.coach.ask': 'Rückmeldung vom Coach',
  'scripts.coach.again': 'Neue Rückmeldung',
  'scripts.coach.asking': 'Coach denkt nach …',
  'scripts.coach.failed': 'Der Coach konnte gerade nicht antworten.',
  'scripts.coach.remaining': 'heute noch {count}',
  'scripts.coach.hint':
    'An die KI geht nur der Wortvergleich dieses Durchgangs: welche Wörter sicher, ungefähr oder gar nicht kamen, was du zusätzlich gesagt hast, Tempo und Dauer – nie der Ton. Gespeichert wird nichts.'
};

export const en: Record<keyof typeof de, string> = {
  'scripts.coach.label': 'AI coach',
  'scripts.coach.description': 'Feedback from the AI after a spoken run.',
  'scripts.coach.ask': 'Feedback from the coach',
  'scripts.coach.again': 'New feedback',
  'scripts.coach.asking': 'Coach is thinking …',
  'scripts.coach.failed': 'The coach could not answer right now.',
  'scripts.coach.remaining': '{count} left today',
  'scripts.coach.hint':
    'Only the word comparison of this run goes to the AI: which words came out safely, roughly or not at all, what you said in addition, pace and duration – never the sound. Nothing is stored.'
};
