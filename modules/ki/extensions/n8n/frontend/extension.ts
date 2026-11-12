import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages.ts';

/**
 * Agenten über n8n - eine Erweiterung der KI (KI 1.1). Sie meldet sich unsichtbar als `ki.n8n` an
 * (`kind: 'system'`, `extends`) und bringt nur Texte: Agenten legt man unter Einstellungen →
 * Verbindungen an, im Chat stehen sie im Modell-Menü.
 */
export function register(): void {
  modules.register({
    id: 'ki.n8n',
    label: 'ki.n8n.label',
    description: 'ki.n8n.description',
    icon: 'Workflow',
    href: '',
    order: 120,
    kind: 'system',
    extends: 'ki',
    builtin: true,
    messages: { de, en }
  });
}
