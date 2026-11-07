import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Frappe - eine Erweiterung von Automationen: was in Frappe automatisch läuft, sehen und schalten;
 * Frappe als Auslöser (Webhooks dort → Ereignisse hier) und als Ziel eigener Regeln.
 *
 * Sie meldet sich als `automationen.frappe` an, unsichtbar (`kind: 'system'`, `extends`), und bringt
 * die Auswahl der Auslöser auf die Einstellungsseite von Automationen (`automationen.settings`).
 */
export function register(): void {
  modules.register({
    id: 'automationen.frappe',
    label: 'Frappe',
    description: 'automationen.frappe.description',
    icon: 'Workflow',
    href: '',
    order: 120,
    kind: 'system',
    extends: 'automationen',
    builtin: true,
    contributions: {
      'automationen.settings': () => import('./FrappeTriggerSettings.svelte')
    },
    messages: { de, en }
  });
}
