import { modules } from '#core/shell/registry.svelte.ts';
import type { WindowDefinition } from '#core/shell/windows.ts';
import { isEmbedded } from '#core/shell/windowManager.svelte.ts';
import { isChord, isEditable } from './lib/shortcuts';
import { de, en } from './messages';

/**
 * Der Desktop meldet sich an - als **System-Modul**: keine App im App-Menü,
 * sondern drei Steckplätze der Hülle (Core 1.0.2):
 *
 * - `overlay`: die Fensterebene über jeder Seite
 * - `header-start`: links in der Kopfzeile, neben dem Reiter der App, die Fenster (Taskleiste)
 * - `header-end`: rechts Beiträge von Erweiterungen (Platz `desktop.header-end`), etwa „Support“
 *   aus `desktop.support`
 *
 * Dazu zwei Fensterarten. Welche Fenster offen sind, hält der Core
 * (`windowManager`), damit jeder eines öffnen kann, ohne dieses Modul zu kennen.
 */

const WINDOWS: WindowDefinition[] = [
  {
    kind: 'desktop.page',
    title: 'Seite',
    size: { width: 1100, height: 700 },
    // Seiten der App - `windowManager.openPage()` nimmt diese Art.
    opensPages: true,
    load: () => import('./windows/PageWindow.svelte')
  },
  {
    kind: 'desktop.link',
    title: 'Webseite',
    icon: 'Globe',
    size: { width: 960, height: 620 },
    // Fremde Adressen - `windowManager.openLink()` nimmt diese Art.
    opensLinks: true,
    load: () => import('./windows/LinkWindow.svelte')
  }
];

/**
 * In einem Fenster mit einer Seite der App läuft die App eingebettet - Tasten erreichen den
 * Desktop draußen nicht. Alt+Umschalt-Kürzel reicht sie deshalb an ihn weiter (nur an dieselbe
 * Herkunft); ob sie gelten, entscheidet der Desktop. In Eingabefeldern nicht.
 */
let weiterreichen = false;

function kuerzelWeiterreichen(): void {
  if (weiterreichen || typeof window === 'undefined' || !isEmbedded()) return;
  weiterreichen = true;
  window.addEventListener('keydown', (event) => {
    if (event.defaultPrevented || !isChord(event) || isEditable(event.target)) return;
    event.preventDefault();
    window.parent.postMessage({ type: 'desktop.shortcut', code: event.code }, location.origin);
  });
}

export function register(): void {
  kuerzelWeiterreichen();
  modules.register({
    id: 'desktop',
    label: 'Desktop',
    icon: 'Box',
    href: '',
    order: 1,
    kind: 'system',
    builtin: true,
    messages: { de, en },
    slots: {
      overlay: () => import('./components/WindowLayer.svelte'),
      // Die Fenster stehen als Reiter gleich neben dem Reiter der App - alles Offene an einer Stelle.
      'header-start': () => import('./components/Taskbar.svelte'),
      'header-end': () => import('./components/HeaderEnd.svelte')
    },
    windows: WINDOWS
  });
}
