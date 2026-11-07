import { modules } from '#core/shell/registry.svelte.ts';
import { registerLocalRecognition } from '#modules/scripts/public/index.ts';
import { de, en } from './messages';
import { useWhisperRecognition, WHISPER_MODELS } from './whisperRecognition.svelte';

/**
 * Erkennung auf dem Gerät (Whisper) - eine Erweiterung von „Skript üben“ (1.0).
 *
 * Meldet ihre Erkennung am Platz des Moduls an (`registerLocalRecognition`); das Modul nimmt sie nur,
 * solange die Erweiterung an ist. Das große Paket `@huggingface/transformers` lädt sie erst, wenn
 * jemand sie wirklich benutzt.
 */
export function register(): void {
  modules.register({
    id: 'scripts.whisper',
    label: 'scripts.whisper.label',
    description: 'scripts.whisper.description',
    icon: 'Headphones',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'scripts',
    builtin: true,
    messages: { de, en }
  });
  registerLocalRecognition({ id: 'scripts.whisper', models: WHISPER_MODELS, create: useWhisperRecognition });
}
