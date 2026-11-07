import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Links und Support - eine Erweiterung des Desktops: der Knopf „Support“ rechts in der Kopfzeile
 * (Platz `desktop.header-end`), mit eigenen Links und dem Weg zum Support.
 */
export function register(): void {
  modules.register({
    id: 'desktop.support',
    label: 'Links und Support',
    description: 'desktop.support.description',
    icon: 'Link',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'desktop',
    builtin: true,
    contributions: {
      'desktop.header-end': () => import('./SupportButton.svelte')
    },
    messages: { de, en }
  });
}
