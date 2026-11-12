import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import CrmSettingsTab from './components/CrmSettingsTab.svelte';
import { crmSettingsSpec } from './lib/settings';

/**
 * Das CRM meldet sich an - das Gegenstück zu `ready()` in
 * `modules/crm/backend/apps.py`.
 *
 * Die Einstellungen betreffen nur die Darstellung (je Konto); was ein Team
 * gemeinsam benutzt, stellt nicht jedes Konto für sich ein. Die Tabellen erscheinen in der Sicherung unter diesen
 * Namen; sie wird **ganz** exportiert, weil die Daten allen gehören.
 */
export function register(): void {
  modules.register({
    id: 'crm',
    label: 'CRM',
    // Beschreibung, Untereinträge, Widget und Tabellennamen als Schlüssel - der Core zeigt sie mit `t()`.
    description: 'crm.description',
    icon: 'Building2',
    href: '/crm',
    settingsHref: '/crm/einstellungen',
    order: 20,
    builtin: true,
    // Nutzer-Hilfe (Core 1.3.8, CRM 0.8): „?“ in der Kopfzeile öffnet die passende Stelle.
    help: {
      '/crm': 'module/crm/hilfe/',
      '/crm/import': 'module/crm/hilfe/#von-excel-ins-crm',
      '/crm/dubletten': 'module/crm/hilfe/#dubletten',
      '/crm/wiedervorlagen': 'module/crm/hilfe/#wiedervorlagen',
      '/crm/organisation/*': 'module/crm/hilfe/#wiedervorlagen'
    },
    children: [
      // Eine Liste (CRM 0.7); „Leads“ und „Kunden“ sind gespeicherte Filter davon.
      { label: 'crm.nav.organizations', href: '/crm' },
      { label: 'crm.nav.leads', href: '/crm?status=offen' },
      { label: 'crm.nav.customers', href: '/crm?status=kunde' },
      // Saubere Daten (CRM 0.8).
      { label: 'crm.nav.followups', href: '/crm/wiedervorlagen' },
      { label: 'crm.nav.duplicates', href: '/crm/dubletten' },
      { label: 'crm.nav.settings', href: '/crm/einstellungen' }
    ],
    settings: {
      spec: crmSettingsSpec,
      component: CrmSettingsTab
    },
    // Erste Schritte (Core 1.3.8, Onboarding): erledigt, sobald das Konto selbst etwas angelegt hat
    // (`register_onboarding_check` in apps.py); anlegen lässt sich auch üben.
    onboarding: [
      { id: 'crm.organisation-anlegen', target: 'crm.neu', title: 'crm.onboarding.organization', hint: 'crm.onboarding.organization.hint', href: '/crm', practice: true, order: 10 },
      { id: 'crm.kontakt-anlegen', title: 'crm.onboarding.contact', hint: 'crm.onboarding.contact.hint', href: '/crm', practice: true, order: 20 },
      { id: 'crm.wiedervorlage-anlegen', title: 'crm.onboarding.followup', hint: 'crm.onboarding.followup.hint', href: '/crm/wiedervorlagen', practice: true, order: 30 },
      { id: 'crm.einstellungen', title: 'crm.onboarding.settings', hint: 'crm.onboarding.settings.hint', href: '/crm/einstellungen', admin: true, manual: true, order: 40 }
    ],
    widgets: [
      {
        type: 'crm.leads',
        title: 'crm.widget.leads.title',
        description: 'crm.widget.leads.description',
        icon: 'Building2',
        category: 'kpi',
        sizes: ['s', 'm'],
        load: () => import('./widgets/LeadsWidget.svelte'),
        href: '/crm',
        // Groß: alle Phasen der Pipeline mit ihrer Zahl (Core 1.3.2, Widgets mit Detailansicht).
        detail: () => import('./widgets/LeadsDetail.svelte'),
        multiple: false
      }
    ],
    backupLabels: {
      crm_organizations: 'crm.backup.organizations',
      crm_contacts: 'crm.backup.contacts',
      crm_activities: 'crm.backup.activities',
      crm_followups: 'crm.backup.followups'
    },
    messages: { de, en }
  });
}
