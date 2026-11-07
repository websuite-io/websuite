import {
  asNumber,
  oneOf,
  type ModuleSettingsSpec,
  type ModuleValues
} from '#core/platform/settingsDraft.ts';

/**
 * Was „Skript üben" einstellt: Bewertung und Spracherkennung.
 *
 * Lag bis zum Umbau nach dem White Paper in der Plattform (`settingsDraft.ts`) -
 * mit `MODULE_ID = 'scripts'` fest eingetragen. Jetzt beschreibt das Modul seine
 * Felder selbst und meldet die Beschreibung an seinem Registry-Eintrag an; die
 * Einstellungsseite rechnet damit, ohne die Felder zu kennen.
 *
 * Gespeichert wird in `core.ModuleSettings` unter `scripts`.
 */

export const MODULE_ID = 'scripts';

export type SpeechEngine = 'auto' | 'webspeech' | 'local';

export const DEFAULT_WHISPER_MODEL = 'onnx-community/whisper-base';

export interface ScriptSettings {
  wrong_word_penalty: number;
  missing_word_penalty: number;
  extra_word_penalty: number;
  success_reward: number;
  speech_engine: SpeechEngine;
  whisper_model: string;
  /** Einmal am Tag an fällige Übungen erinnern, über die Meldungen des Core (1.0). */
  due_reminder: boolean;
  /** Aufnahmen älter als so viele Tage löschen; 0 heißt behalten (1.0). */
  recordings_keep_days: number;
}

const ENGINE_VALUES: readonly SpeechEngine[] = ['auto', 'webspeech', 'local'];

export function defaultScriptSettings(): ScriptSettings {
  return {
    wrong_word_penalty: 0.5,
    missing_word_penalty: 0.5,
    extra_word_penalty: 0.5,
    success_reward: 1.0,
    speech_engine: 'auto',
    whisper_model: DEFAULT_WHISPER_MODEL,
    due_reminder: true,
    recordings_keep_days: 0
  };
}

/**
 * Gültige Werte aus dem, was der Server liefert - jedes Feld mit Rückfall.
 *
 * Bei einem Fehler kommen die Vorgaben und **nicht** `undefined`:
 * `errorDetection.ts` rechnet mit diesen Zahlen, und eine stille `NaN` würde die
 * Bewertung verderben, ohne dass irgendwo etwas bricht.
 */
export function scriptSettingsFromApi(values: Record<string, unknown> | null | undefined): ScriptSettings {
  const fallback = defaultScriptSettings();
  const eigen = values ?? {};
  return {
    wrong_word_penalty: asNumber(eigen.wrong_word_penalty, fallback.wrong_word_penalty),
    missing_word_penalty: asNumber(eigen.missing_word_penalty, fallback.missing_word_penalty),
    extra_word_penalty: asNumber(eigen.extra_word_penalty, fallback.extra_word_penalty),
    success_reward: asNumber(eigen.success_reward, fallback.success_reward),
    speech_engine: oneOf(eigen.speech_engine, ENGINE_VALUES, fallback.speech_engine),
    whisper_model:
      typeof eigen.whisper_model === 'string' && eigen.whisper_model
        ? eigen.whisper_model
        : fallback.whisper_model,
    due_reminder: eigen.due_reminder !== false,
    recordings_keep_days: Math.max(0, Math.min(3650, Math.round(asNumber(eigen.recordings_keep_days, 0))))
  };
}

/** Die Beschreibung, die die Plattform zum Laden, Vergleichen und Speichern braucht. */
export const scriptSettingsSpec: ModuleSettingsSpec = {
  module: MODULE_ID,
  defaults: () => defaultScriptSettings() as unknown as ModuleValues,
  fromApi: (values) => scriptSettingsFromApi(values) as unknown as ModuleValues,
  sections: {
    grading: ['wrong_word_penalty', 'missing_word_penalty', 'extra_word_penalty', 'success_reward'],
    recognition: ['speech_engine', 'whisper_model'],
    reminder: ['due_reminder'],
    recordings: ['recordings_keep_days']
  }
};
