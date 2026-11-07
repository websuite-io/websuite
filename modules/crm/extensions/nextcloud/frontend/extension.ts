import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Nextcloud-Ordner - eine Erweiterung des CRM: an der Organisation (Platz `crm.organization`) der
 * Pfad ihres Ordners in Nextcloud, mit Stand als Punkt, „Anlegen“, wenn er fehlt, und „In Nextcloud
 * öffnen“. Unsichtbar (`kind: 'system'`, `extends`), geschaltet in den Einstellungen des CRM.
 * Setzen und Anlegen nur für Administratoren; in den Einstellungen des CRM (Platz `crm.settings`)
 * der Wurzelordner, unter dem jeder Ordner liegen muss.
 */
export function register(): void {
  modules.register({
    id: 'crm.nextcloud',
    label: 'Nextcloud',
    description: 'crm.nextcloud.description',
    icon: 'Folder',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    contributions: {
      'crm.organization': () => import('./OrganizationFolder.svelte'),
      'crm.settings': () => import('./FolderSettings.svelte')
    },
    messages: { de, en }
  });
}
