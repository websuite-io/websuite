import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Frappe meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Ein **System-Modul**: keine App im Menü, nur die Einstellungsseite (Einstellungen → Module →
 * Frappe) mit Verbindung, Stand der Instanz und den Apps, die die Erweiterungen der Module brauchen.
 */
export function register(): void {
  modules.register({
    id: 'frappe',
    label: 'frappe.title',
    description: 'frappe.description',
    icon: 'Package',
    href: '',
    settingsHref: '/frappe/einstellungen',
    order: 90,
    kind: 'system',
    builtin: true,
    help: { '/frappe/einstellungen': 'module/frappe/hilfe/' },
    messages: { de, en }
  });
}
