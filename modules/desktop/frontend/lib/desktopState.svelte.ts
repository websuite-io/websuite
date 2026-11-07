import { apiFetch, readJson } from '#core/api/http.ts';
import { csrfToken } from '#core/api/csrf.ts';
import { windowManager } from '#core/shell/windowManager.svelte.ts';
import { Saver, restoreSnapped, toStored, type ServerState } from './persist';
import { snapState } from './snapState.svelte';

/**
 * Was der Desktop neben den Fenstern hält (Desktop 0.4): ob die Fenster des Kontos geladen sind,
 * ob die Tastenkürzel gelten, ob die Übersicht der Kürzel offen ist, welches Fenster gerade mit
 * der Tastatur verschoben wird.
 *
 * **Fenster je Konto:** beim ersten Zeichnen kommen die Fenster vom Server
 * (`/api/desktop/windows`) und ersetzen, was der Tab im `sessionStorage` hatte - so sieht nach
 * einem Kontowechsel im selben Tab niemand die Fenster des vorigen Kontos. Danach geht jede
 * Änderung, gebündelt, zurück. Bis zur Antwort zeigt der Desktop keine Fenster.
 */

const URL = '/api/desktop/windows';

async function send(body: string, keepalive: boolean): Promise<boolean> {
  try {
    const response = await apiFetch(URL, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body,
      keepalive
    });
    return response.ok;
  } catch {
    return false;
  }
}

class DesktopState {
  /** Die Antwort des Servers ist da (oder er war nicht zu erreichen) - erst dann zeigt der Desktop Fenster. */
  ready = $state(false);
  /** Die Fenster stammen vom Server - nur dann wird zurückgeschrieben, sonst überschriebe ein Ausfall sie. */
  synced = $state(false);
  shortcuts = $state(true);
  overviewOpen = $state(false);
  /** Das Fenster, das gerade mit den Pfeiltasten verschoben wird (Alt+Umschalt+M). */
  moving = $state<string | null>(null);
  /** Was ein Bildschirmleser hören soll - etwa „Linke Hälfte“ nach einem Kürzel. */
  announcement = $state('');

  readonly saver = new Saver(send);

  /** Die Fenster des Kontos laden. Zweimal aufgerufen lädt es einmal. */
  async load(): Promise<void> {
    if (this.ready) return;
    try {
      const response = await apiFetch(URL);
      const body = await readJson<ServerState>(response);
      if (response.ok && body) {
        windowManager.replace(body.windows ?? []);
        const ids = new Set(windowManager.all.map((w) => w.id));
        snapState.snapped = restoreSnapped(body.snapped, ids);
        this.shortcuts = body.shortcuts !== false;
        this.saver.known(this.payload());
        this.synced = true;
      }
    } catch {
      // Kein Server - dann gilt, was der Tab hatte, und gespeichert wird nicht.
    }
    this.ready = true;
  }

  /** Der Rumpf für den Server aus dem, was gerade offen ist. */
  payload(): string {
    return JSON.stringify(toStored(windowManager.snapshot(), $state.snapshot(snapState.snapped)));
  }

  async setShortcuts(on: boolean): Promise<boolean> {
    const before = this.shortcuts;
    this.shortcuts = on;
    const ok = await send(JSON.stringify({ shortcuts: on }), false);
    if (!ok) this.shortcuts = before;
    return ok;
  }

  announce(text: string): void {
    // Erst leeren: derselbe Text zweimal hintereinander würde sonst nicht noch einmal gelesen.
    this.announcement = '';
    queueMicrotask(() => (this.announcement = text));
  }
}

export const desktopState = new DesktopState();
