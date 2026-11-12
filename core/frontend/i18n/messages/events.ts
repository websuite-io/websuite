/** Ereignisse der Module und Aufgaben des Core (`platform/events.py`, `platform/apps.py`). */
export const de = {
  'events.schedule.failed': 'Aufgabe gescheitert',
  'events.schedule.recovered': 'Aufgabe läuft wieder',
  'events.cleanup.schedule': 'Alte Ereignisse aufräumen',
  'uploads.cleanup.schedule': 'Zwischenspeicher der Uploads aufräumen',
  'media.cleanup.schedule': 'Unbenutzte Medien aufräumen'
};

export const en: Record<keyof typeof de, string> = {
  'events.schedule.failed': 'Task failed',
  'events.schedule.recovered': 'Task running again',
  'events.cleanup.schedule': 'Clean up old events',
  'uploads.cleanup.schedule': 'Clean up the upload cache',
  'media.cleanup.schedule': 'Clean up unused media'
};
