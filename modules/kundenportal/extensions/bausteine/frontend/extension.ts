import { ListChecks } from '@lucide/svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { hasQuestions, nav } from './nav.svelte';

/**
 * Bausteine im Portal - eine Erweiterung des Kunden-Portals: „Fragen für Sie“ (`/kundenportal/fragen`, eine
 * Seite je Baustein) mit Eintrag in der Seitenleiste, sobald es Fragen gibt, die wartenden auf der Übersicht
 * (`kundenportal.portal.top`), ein Abschnitt in der Hilfe (`kundenportal.help`), und am Baustein im Team
 * „Im Portal freigeben“ (`projekte.bausteine.asset`), der Stand als Punkt in der Liste und an der Organisation
 * (`projekte.bausteine.asset.state`).
 * Braucht das Modul Projekte (`depends_on`) und dort die Bausteine - ohne sie liefert der Server keine Fragen,
 * dann bleiben Eintrag und Karte weg.
 */
export function register(): void {
  modules.register({
    id: 'kundenportal.bausteine',
    label: 'Bausteine im Portal',
    description: 'kundenportal.bausteine.description',
    icon: 'ListChecks',
    href: '',
    order: 98,
    kind: 'system',
    extends: 'kundenportal',
    builtin: true,
    pages: ['/kundenportal/fragen'],
    // „?“ in der Kopfzeile: der Abschnitt „Fragen für Sie“ auf der Hilfeseite des Portals (`kundenportal.help`).
    help: { '/kundenportal/fragen': '/kundenportal/hilfe#fragen-fuer-sie', '/kundenportal/fragen/*': '/kundenportal/hilfe#fragen-fuer-sie' },
    sideGroups: {
      kundenportal: () =>
        !hasQuestions()
          ? []
          : [{ items: [{ id: 'fragen', label: t('kundenportal.bausteine.title'), href: '/kundenportal/fragen', icon: ListChecks, count: nav.waiting || null }] }]
    },
    contributions: {
      'kundenportal.portal.top': () => import('./QuestionsCard.svelte'),
      'kundenportal.help': () => import('./PortalHelp.svelte'),
      'projekte.bausteine.asset': () => import('./AssetRelease.svelte'),
      // Der Stand im Portal als Punkt in der Liste der Bausteine und an der Karte der Organisation im CRM.
      'projekte.bausteine.asset.state': () => import('./ReleaseDot.svelte')
    },
    messages: { de, en }
  });
}
