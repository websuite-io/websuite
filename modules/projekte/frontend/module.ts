import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Projekte melden sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Auf der Seite einer Organisation im CRM stehen ihre Projekte über einen Beitrag
 * (`contributions`): das CRM bietet den Platz `crm.organization` an und weiss nichts von ihnen.
 * Die Projektseite bietet Erweiterungen Plätze an: `projekte.project.links` (Abschnitte unter „Verbindungen“,
 * etwa Tickets aus `projekte.tickets`), `projekte.milestone` (an der Zeile eines Meilensteins),
 * `projekte.milestone.open` und `projekte.task.open` („Öffnen in …“, etwa Nextcloud Deck), `projekte.milestones.add`
 * und `projekte.project.timeline`.
 * Im Formular einer Leistung wählt `ServiceProjectPicker` das Projekt (Platz
 * `leistungen.service.project`) - die Projekte kennen nur den Platz und seine Props, nicht das
 * Modul Leistungen; ohne Leistungen bleibt der Platz einfach ungenutzt.
 */
export function register(): void {
  modules.register({
    id: 'projekte',
    label: 'projekte.module.label',
    description: 'projekte.description',
    icon: 'Kanban',
    href: '/projekte',
    // Einstellungen → Module führt hierher: die Erweiterungen schalten sich im Modul (Projekt 1.0).
    settingsHref: '/projekte/einstellungen',
    // Erste Schritte (Core 1.3.8, Onboarding): erledigt per Prüfung in apps.py; anlegen lässt sich üben.
    onboarding: [
      { id: 'projekte.projekt-anlegen', target: 'projekte.neu', title: 'projekte.onboarding.project', hint: 'projekte.onboarding.project.hint', href: '/projekte', practice: true, order: 10 },
      { id: 'projekte.aufgabe-anlegen', title: 'projekte.onboarding.task', hint: 'projekte.onboarding.task.hint', href: '/projekte', practice: true, order: 20 },
      { id: 'projekte.einstellungen', title: 'projekte.onboarding.settings', hint: 'projekte.onboarding.settings.hint', href: '/projekte/einstellungen', admin: true, manual: true, order: 40 }
    ],
    order: 26,
    builtin: true,
    // Nutzer-Hilfe (Projekt 0.8): „?“ in der Kopfzeile öffnet die passende Stelle.
    help: {
      '/projekte': 'module/projekte/hilfe/',
      '/projekte/projekt/*': 'module/projekte/hilfe/#die-projektseite',
      '/projekte/aufgaben': 'module/projekte/hilfe/#meine-aufgaben',
      '/projekte/vorlagen': 'module/projekte/hilfe/#vorlagen',
      '/projekte/import': 'module/projekte/hilfe/#aufgaben-importieren',
      '/projekte/einstellungen': 'module/projekte/hilfe/#einstellungen'
    },
    contributions: {
      'crm.organization': () => import('./components/OrganizationProjects.svelte'),
      'leistungen.service.project': () => import('./components/ServiceProjectPicker.svelte')
    },
    backupLabels: {
      projekte_projects: 'projekte.backup.projects',
      projekte_milestones: 'projekte.backup.milestones',
      projekte_tasks: 'projekte.backup.tasks',
      projekte_task_comments: 'projekte.backup.comments',
      projekte_templates: 'projekte.backup.templates',
      projekte_task_attachments: 'projekte.backup.attachments'
    },
    messages: { de, en }
  });
}
