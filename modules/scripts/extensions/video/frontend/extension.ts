import { Video } from '@lucide/svelte';
import { modules } from '#core/shell/registry.svelte.ts';
import { registerScriptMode } from '#modules/scripts/public/index.ts';
import { de, en } from './messages';

/**
 * Video und Teleprompter - eine Erweiterung von „Skript üben“ (1.0, geplant seit 0.9): ein weiterer
 * Modus am Skript (`/scripts/<id>/video`), der den Text als Teleprompter ablaufen lässt und dabei mit
 * der Kamera aufnimmt. Aufnahme, Hochladen und die Liste der eigenen Aufnahmen kommen aus dem Modul
 * (`public/`), mit denselben Grenzen wie die Sprechübung; einen eigenen Server-Teil hat sie nicht.
 * Ist sie aus, fehlt der Modus, und die Hülle sperrt die Seite (`pages`).
 */
export function register(): void {
  modules.register({
    id: 'scripts.video',
    label: 'scripts.video.label',
    description: 'scripts.video.description',
    icon: 'Mic',
    href: '',
    order: 110,
    kind: 'system',
    extends: 'scripts',
    builtin: true,
    pages: ['/scripts/*/video'],
    help: { '/scripts/*/video': 'module/skript/hilfe/#teleprompter-und-video' },
    messages: { de, en }
  });
  registerScriptMode({ id: 'scripts.video', label: 'scripts.video.mode', icon: Video, path: 'video' });
}
