import { afterEach, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import {
  hasLocalRecognition,
  localModels,
  registerLocalRecognition,
  useLocalRecognition,
  usesLocalRecognition
} from '#modules/scripts/public/index.ts';
import { WHISPER_MODELS } from './whisperRecognition.svelte';

/**
 * Aus heißt aus (`scripts.whisper`): ist die Erweiterung aus, gibt es keine Erkennung auf dem Gerät -
 * keine Modelle, keine Wahl „Lokal“, und die Übungen nehmen die des Browsers.
 */
const fake = { marker: 'whisper' } as unknown as ReturnType<typeof useLocalRecognition>;
registerLocalRecognition({ id: 'scripts.whisper', models: WHISPER_MODELS, create: () => fake });

afterEach(() => modules.setAvailable(null));

describe('scripts.whisper', () => {
  it('an: die Übungen bekommen Whisper und seine Modelle', () => {
    modules.setAvailable(['scripts', 'scripts.whisper']);
    expect(hasLocalRecognition()).toBe(true);
    expect(localModels().map((m) => m.id)).toContain('onnx-community/whisper-base');
    expect(useLocalRecognition()).toBe(fake);
    expect(usesLocalRecognition('local', true, hasLocalRecognition())).toBe(true);
  });

  it('aus: nichts davon, und „Lokal“ fällt auf den Browser zurück', () => {
    modules.setAvailable(['scripts']);
    expect(hasLocalRecognition()).toBe(false);
    expect(localModels()).toEqual([]);
    const recognizer = useLocalRecognition();
    expect(recognizer).not.toBe(fake);
    expect(recognizer.isSupported).toBe(false);
    expect(usesLocalRecognition('local', true, hasLocalRecognition())).toBe(false);
    expect(usesLocalRecognition('auto', false, hasLocalRecognition())).toBe(false);
  });
});
