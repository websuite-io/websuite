import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Zeitplan - eine Erweiterung der Projekte (Projekt 0.6/1.0): die Aufgaben eines Projekts als Balken
 * von Beginn bis Frist, Meilensteine als Raute, ziehen verschiebt (Platz `projekte.project.timeline`,
 * dort eine dritte Ansicht neben Liste und Board). Schreibt nur Beginn und Frist der Aufgaben über
 * `/api/db` - dieselben Rechte wie in der Liste. Ohne die Erweiterung gibt es die Ansicht nicht.
 */
export function register(): void {
  modules.register({
    id: 'projekte.gantt',
    label: 'Zeitplan',
    description: 'projekte.gantt.description',
    icon: 'Calendar',
    href: '',
    order: 102,
    kind: 'system',
    extends: 'projekte',
    builtin: true,
    contributions: {
      'projekte.project.timeline': () => import('./Timeline.svelte')
    },
    messages: { de, en }
  });
}
