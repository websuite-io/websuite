import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Projekte im Portal - eine Erweiterung des Kunden-Portals: eine Seite je Projekt
 * (`/kundenportal/projekt/…`) und die Wahl des Projekts bei einem neuen Anliegen. Eine eigene Liste
 * und einen Eintrag in der Seitenleiste gibt es seit 25.10.2026 nicht mehr - die Projekte stehen
 * unter „Leistungen“ (Erweiterung `kundenportal.leistungen`, nach Projekten gruppiert), deren Kopf
 * hierher führt. Braucht das Modul Projekte (`depends_on` in `extension.json`).
 */
export function register(): void {
  modules.register({
    id: 'kundenportal.projekte',
    label: 'Projekte im Portal',
    description: 'kundenportal.projekte.description',
    icon: 'Kanban',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'kundenportal',
    builtin: true,
    pages: ['/kundenportal/projekt'],
    contributions: {
      'kundenportal.portal.newRequest': () => import('./ProjectChoice.svelte')
    },
    messages: { de, en }
  });
}
