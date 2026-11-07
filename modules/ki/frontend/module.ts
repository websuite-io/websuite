import { modules } from '#core/shell/registry.svelte.ts';
import type { WindowDefinition } from '#core/shell/windows.ts';
import { de, en } from './messages';

/**
 * Die KI meldet sich an: eine App `/ki` (große Ansicht mit den Unterhaltungen), der Knopf unten
 * rechts mit dem Mini-Chat (Steckplatz `floating` der Hülle) und die Fensterart `ki.chat` für den
 * Desktop. Ob der Knopf erscheint, sagt der Server (`/api/ki/status`: Recht `ki.chat`, Verbindung).
 */
const WINDOWS: WindowDefinition[] = [
  {
    kind: 'ki.chat',
    title: 'KI',
    icon: 'Sparkles',
    size: { width: 440, height: 620 },
    load: () => import('./components/KiWindow.svelte')
  }
];

export function register(): void {
  modules.register({
    id: 'ki',
    label: 'ki.module.label',
    description: 'ki.description',
    icon: 'Sparkles',
    href: '/ki',
    order: 70,
    builtin: true,
    settingsHref: '/ki/einstellungen',
    // Nutzer-Hilfe (`docs/module/ki/hilfe.md`); bei gleicher Länge gilt der erste Eintrag - `*` zuletzt.
    help: {
      '/ki': 'module/ki/hilfe/',
      '/ki/einstellungen': 'module/ki/hilfe/#einstellungen',
      '/ki/*': 'module/ki/hilfe/#unterhaltungen-verwalten'
    },
    slots: {
      floating: () => import('./components/KiButton.svelte')
    },
    windows: WINDOWS,
    backupLabels: { ki_conversations: 'ki.backup.conversations', ki_messages: 'ki.backup.messages' },
    messages: { de, en }
  });
}
