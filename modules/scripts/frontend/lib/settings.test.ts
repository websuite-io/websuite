import { describe, expect, it } from 'vitest';
import {
  defaultSettings,
  fromApi,
  isDirty,
  toApi
} from '#core/platform/settingsDraft.ts';
import {
  defaultScriptSettings,
  scriptSettingsFromApi,
  scriptSettingsSpec
} from './settings';

/**
 * Die Felder von „Skript üben" - durch dieselbe Rechnung, die die
 * Einstellungsseite benutzt. Lag bis zum Umbau nach dem White Paper im Test der
 * Plattform.
 */
const SPECS = [scriptSettingsSpec];

describe('scriptSettingsFromApi', () => {
  it('liest alle Felder', () => {
    const settings = scriptSettingsFromApi({
      wrong_word_penalty: 0.25,
      missing_word_penalty: 0.75,
      extra_word_penalty: 1,
      success_reward: 2,
      speech_engine: 'local',
      whisper_model: 'onnx-community/whisper-small'
    });

    expect(settings.success_reward).toBe(2);
    expect(settings.speech_engine).toBe('local');
    expect(settings.whisper_model).toBe('onnx-community/whisper-small');
  });

  it('fällt auf die Vorgaben zurück, wenn das Modul noch nie gespeichert hat', () => {
    // Genau der Fall nach der Migration: die Plattformzeile steht, die
    // Modulzeile gibt es noch nicht.
    const settings = scriptSettingsFromApi(undefined);

    expect(settings.success_reward).toBe(1.0);
    expect(settings.whisper_model).toBe('onnx-community/whisper-base');
  });

  it('weist einen unbekannten Wert ab statt ihn durchzulassen', () => {
    expect(scriptSettingsFromApi({ speech_engine: 'telepathie' }).speech_engine).toBe('auto');
  });

  it('macht aus einer Zeichenkette eine Zahl, nie NaN', () => {
    // `errorDetection.ts` rechnet mit diesen Zahlen - eine stille `NaN` würde die
    // Bewertung verderben, ohne dass irgendwo etwas bricht.
    expect(scriptSettingsFromApi({ wrong_word_penalty: '0.75' }).wrong_word_penalty).toBe(0.75);
    expect(scriptSettingsFromApi({ wrong_word_penalty: 'viel' }).wrong_word_penalty).toBe(0.5);
  });
});

describe('durch die Einstellungsseite', () => {
  it('steht unter scripts und nirgends sonst', () => {
    const payload = toApi(defaultSettings(SPECS), SPECS);

    expect(Object.keys(payload.modules!)).toEqual(['scripts']);
    expect(Object.keys(payload.modules!.scripts).sort()).toEqual([
      'due_reminder',
      'extra_word_penalty',
      'missing_word_penalty',
      'recordings_keep_days',
      'speech_engine',
      'success_reward',
      'whisper_model',
      'wrong_word_penalty'
    ]);
  });

  it('trennt Bewertung und Erkennung als Abschnitte', () => {
    const saved = defaultSettings(SPECS);
    const draft = defaultSettings(SPECS);
    draft.modules.scripts.whisper_model = 'onnx-community/whisper-small';

    expect(isDirty(saved, draft, SPECS, 'scripts.recognition')).toBe(true);
    expect(isDirty(saved, draft, SPECS, 'scripts.grading')).toBe(false);
  });

  it('übersieht die Einstellungen eines fremden Moduls', () => {
    const settings = fromApi({ modules: { crm: { success_reward: 99 } } }, SPECS);
    expect(settings.modules.scripts).toEqual(defaultScriptSettings());
  });

  it('kommt durch fromApi unverändert zurück', () => {
    const settings = defaultSettings(SPECS);
    settings.modules.scripts.success_reward = 2.5;
    settings.modules.scripts.speech_engine = 'webspeech';

    expect(fromApi(toApi(settings, SPECS), SPECS)).toEqual(settings);
  });
});
