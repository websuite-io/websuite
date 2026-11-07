import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Das Kunden-Portal meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * `kind: 'portal'`: die Seiten unter `/kundenportal` sind für Kunden (Portal-Konten), nicht im
 * App-Menü des Teams. Das Team verwaltet die Zugänge auf der Seite der Organisation im CRM
 * (`contributions['crm.organization']`), die Erweiterungen des Portals und ihre Einstellungen in den
 * Einstellungen des CRM (`contributions['crm.settings']`, Platz `kundenportal.settings` für die
 * Erweiterungen) - dorthin führt auch Einstellungen → Module (`settingsHref`).
 */
export function register(): void {
  modules.register({
    id: 'kundenportal',
    label: 'kundenportal.module.label',
    description: 'kundenportal.description',
    icon: 'Users',
    href: '/kundenportal',
    // Das Menü oben rechts führt hierher - nicht in die Einstellungen der WebSuite.
    accountHref: '/kundenportal/konto',
    // Geschaltet wird im Modul - beim Portal im Bereich „Kunden-Portal“ der Einstellungen des CRM.
    settingsHref: '/crm/einstellungen?bereich=kundenportal',
    order: 90,
    builtin: true,
    kind: 'portal',
    // Hilfe im Portal (0.6): „?“ in der Kopfzeile führt auf die Hilfeseite des Portals - eine Seite der App,
    // nicht der Doku (die erreicht ein Kunde nicht); die Hilfe fürs Team steht in docs/module/kunden-portal/hilfe.md.
    help: {
      '/kundenportal': '/kundenportal/hilfe',
      '/kundenportal/anliegen': '/kundenportal/hilfe#anliegen',
      '/kundenportal/ticket/*': '/kundenportal/hilfe#anliegen',
      '/kundenportal/rechnungen': '/kundenportal/hilfe#rechnungen',
      '/kundenportal/leistungen': '/kundenportal/hilfe#rechnungen',
      '/kundenportal/dokumente': '/kundenportal/hilfe#dokumente',
      '/kundenportal/konto': '/kundenportal/hilfe#konto',
      '/kundenportal/zugaenge': '/kundenportal/hilfe#konto'
    },
    // Die Seite hinter dem Einladungslink (0.5, Stufe 2) - ohne Anmeldung; geschützt wird am Server.
    public: ['/kundenportal/registrieren'],
    // Spalte und Filter „Portal“ in der Liste der Organisationen im CRM: der Stand steht als Merkmal an
    // der Organisation (`backend/state.py`).
    listFields: {
      'crm.organizations': [
        {
          key: 'portal',
          label: 'kundenportal.field.portal',
          column: 'attributes.kundenportal.portal',
          options: [
            { value: 'registered', label: 'kundenportal.field.portal.registered' },
            { value: 'invited', label: 'kundenportal.field.portal.invited' }
          ]
        }
      ]
    },
    contributions: {
      // Zugänge (nur Admins) und der Ansprechpartner im Portal (0.5).
      'crm.organization': () => import('./components/OrganizationPortal.svelte'),
      // Die Kundenansicht (0.5): das Portal so sehen, wie der Kunde dieser Organisation es sieht.
      'crm.organization.actions': () => import('./components/CustomerViewButton.svelte'),
      'crm.settings': () => import('./components/PortalSettings.svelte')
    },
    messages: { de, en }
  });
}
