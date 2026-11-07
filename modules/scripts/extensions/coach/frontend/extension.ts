import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * KI-Coach - eine Erweiterung von „Skript üben“ (1.0) mit `depends_on: ["ki"]`: nach einem
 * gesprochenen Durchgang eine Rückmeldung der KI aus dem Wortvergleich (Platz `scripts.run.feedback`
 * in der Sprechübung). Den Text der KI zeichnet `Markdown` aus `modules/ki/public`; die Anfrage baut
 * der Server (`backend/api.py`). Das Modul kennt die KI nicht.
 */
export function register(): void {
  modules.register({
    id: 'scripts.coach',
    label: 'scripts.coach.label',
    description: 'scripts.coach.description',
    icon: 'Sparkles',
    href: '',
    order: 120,
    kind: 'system',
    extends: 'scripts',
    builtin: true,
    contributions: {
      'scripts.run.feedback': () => import('./CoachFeedback.svelte')
    },
    messages: { de, en }
  });
}
