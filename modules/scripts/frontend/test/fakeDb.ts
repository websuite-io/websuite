import { registerStores } from '#core/api/testing/idb.ts';

/**
 * Das Test-Doppel der Plattform, mit den Tabellen dieses Moduls.
 *
 * Wer `fakeDb` in einem Test dieses Moduls braucht, importiert es von hier - dann
 * sind die Tabellen angemeldet, bevor der erste Zugriff die Datenbank öffnet.
 */
export const SCRIPT_STORES = [
  'scripts',
  'script_sections',
  'script_branches',
  'script_open_answers',
  'script_versions',
  'learning_progress',
  'practice_attempts',
  'audio_recordings',
  'video_recordings',
  'delivery_runs'
] as const;

registerStores(SCRIPT_STORES);

export { fakeDb, FAKE_USER_ID } from '#core/api/testing/client.ts';
export { clearAll, readAll, readOne } from '#core/api/testing/idb.ts';
