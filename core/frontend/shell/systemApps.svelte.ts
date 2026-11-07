import { loadApps, type SystemApp } from '#core/api/apps.ts';
import { iconName, type IconName } from './registry';
import { modules } from './registry.svelte';

/** Eine App des Systems, wie sie gezeigt wird - mit eigenem Namen und Symbol (Einstellungen → Module und Apps). */
export interface ShownApp extends Omit<SystemApp, 'icon'> {
  icon: IconName;
}

/**
 * Die Apps des Systems (Nextcloud, Bitwarden …), einmal geladen und geteilt -
 * für App-Menü, Dashboard-Kacheln und Einstellungen → Module und Apps.
 *
 * Wie `serverApps` bei Libre Workspace: `ensure()` gibt zurück, was da ist, und lädt
 * beim ersten Mal im Hintergrund - der Katalog der Widgets fragt synchron.
 */
let apps = $state<SystemApp[] | null>(null);
let pending: Promise<SystemApp[]> | null = null;

function shown(app: SystemApp): ShownApp {
  const look = modules.lookOf(app.id);
  return {
    ...app,
    label: look?.label?.trim() || app.label,
    icon: iconName(look?.icon || app.icon || 'Globe'),
    image: look?.image || app.image
  };
}

export const systemApps = {
  /** Mit eigenem Namen und Symbol. */
  get list(): ShownApp[] {
    return (apps ?? []).map(shown);
  },
  /** Wie geliefert - für die Platzhalter in Einstellungen → Module und Apps. */
  get plain(): SystemApp[] {
    return apps ?? [];
  },
  ensure(): ShownApp[] {
    if (apps === null && typeof window !== 'undefined') void this.load();
    return this.list;
  },
  find(id: unknown): ShownApp | undefined {
    return this.list.find((app) => app.id === id);
  },
  load(): Promise<SystemApp[]> {
    pending ??= loadApps()
      .then((list) => (apps = list))
      .catch(() => {
        pending = null;
        return apps ?? [];
      });
    return pending;
  },
  /** Nach einer Änderung (Einstellungen → Module und Apps, Verbindungen). */
  set(list: SystemApp[]): void {
    apps = list;
    pending = Promise.resolve(list);
  },
  reload(): Promise<SystemApp[]> {
    pending = null;
    return this.load();
  }
};

/**
 * Zeigt die App das Fenster-Symbol? Nur, wenn sie ein Fenster erlaubt (`in_window`) und ein Modul
 * Fenster zeichnet. Ein Klick auf die App selbst öffnet immer die Seite im neuen Tab
 * (docs/roadmap/v1-3-1/links.md).
 */
export function windowable(app: ShownApp, available: boolean): boolean {
  return Boolean(app.in_window && available);
}
