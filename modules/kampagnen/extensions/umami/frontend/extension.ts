import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Besucher aus Umami - eine Erweiterung der Kampagnen: der Weg der Leads einer Organisation über die
 * eigenen Seiten (Platz `kampagnen.organization`, seit CRM 0.7 statt `kampagnen.lead`). Die Besucher-Spalten der Übersicht liefert ihr Backend.
 */
export function register(): void {
  modules.register({
    id: 'kampagnen.umami',
    label: 'Besucher aus Umami',
    description: 'kampagnen.umami.description',
    icon: 'ChartColumn',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'kampagnen',
    builtin: true,
    contributions: {
      'kampagnen.organization': () => import('./OrganizationJourney.svelte')
    },
    messages: { de, en }
  });
}
