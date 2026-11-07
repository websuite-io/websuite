import { loadSettings } from '#core/api/account.ts';
import type { SettingsPayload } from '#core/platform/settingsDraft.ts';
import {
  defaultScriptSettings,
  MODULE_ID,
  scriptSettingsFromApi,
  type ScriptSettings
} from '#modules/scripts/frontend/lib/settings.ts';

/**
 * Die Einstellungen dieses Moduls, so wie die Übungsseiten sie brauchen.
 *
 * Eine Stelle statt dreier. Vorher trug jede der drei Übungsseiten ihr eigenes
 * Vorgaben-Literal (`wrong_word_penalty: 0.5, …`) - drei Kopien derselben Zahlen,
 * die beim nächsten neuen Feld auseinanderlaufen.
 *
 * Die Werte liegen in `module_settings` unter dem Schlüssel `scripts`. Das ist
 * genau die Art Wissen, die eine Übungsseite nichts angehen sollte - deshalb
 * steht die Übersetzung hier und nicht dort.
 *
 * Bei einem Fehlschlag kommen die Vorgaben zurück und **nicht** `undefined`:
 * `errorDetection.ts` rechnet mit diesen Zahlen, und eine stille `NaN` würde die
 * Bewertung verderben, ohne dass irgendwo etwas bricht.
 */
export async function loadPracticeSettings(): Promise<ScriptSettings> {
  try {
    const payload = (await loadSettings()) as SettingsPayload | null;
    return scriptSettingsFromApi(payload?.modules?.[MODULE_ID]);
  } catch (error) {
    console.error('[practiceSettings] Laden fehlgeschlagen:', error);
    return defaultScriptSettings();
  }
}
