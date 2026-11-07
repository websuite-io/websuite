import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * MCP - eine Erweiterung des Core (`core.mcp`): KI-Assistenten nutzen die Werkzeuge der Module.
 *
 * Sie meldet sich unsichtbar an (`kind: 'system'`) und bringt ihren Abschnitt in die
 * Einstellungen → Schnittstellen (Platz `core.settings.interfaces`). Ist sie aus, fehlt er.
 */
export function register(): void {
  modules.register({
    id: 'core.mcp',
    label: 'MCP',
    description: 'core.mcp.description',
    icon: 'Puzzle',
    href: '',
    order: 100,
    kind: 'system',
    builtin: true,
    contributions: {
      'core.settings.interfaces': () => import('./McpSettings.svelte')
    },
    messages: { de, en }
  });
}
