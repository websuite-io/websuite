import { get } from 'svelte/store';
import { currentUser } from '#core/auth/auth.ts';
import { loadCustomTables, type CustomTableInfo } from '#core/api/customTables.ts';

/**
 * Die eigenen Tabellen, die dieses Konto lesen darf - einmal geladen und geteilt, für App-Menü,
 * Kopfzeile, Seitenleiste „Daten“ und die Seiten der Tabellen. Wie `systemApps`: `ensure()` gibt
 * zurück, was da ist, und lädt beim ersten Mal (und für ein anderes Konto) im Hintergrund.
 */
let tables = $state<CustomTableInfo[] | null>(null);
let loadedFor: unknown = undefined;
let pending: Promise<CustomTableInfo[]> | null = null;

export const customTables = {
  /** Alle lesbaren Tabellen (auch ohne Eintrag im Menü). */
  get list(): CustomTableInfo[] {
    return tables ?? [];
  },
  /** Geladen? Vorher weiß die Seite nicht, ob es eine Tabelle gibt. */
  get loaded(): boolean {
    return tables !== null;
  },
  /** Die Tabellen für App-Menü und Seitenleiste. */
  get menu(): CustomTableInfo[] {
    return (tables ?? []).filter((table) => table.in_menu);
  },
  ensure(): CustomTableInfo[] {
    const user = get(currentUser);
    if (typeof window !== 'undefined' && user && (tables === null || loadedFor !== user.id)) {
      if (loadedFor !== user.id) pending = null;
      void this.load();
    }
    return this.list;
  },
  bySlug(slug: string): CustomTableInfo | undefined {
    return (tables ?? []).find((table) => table.slug === slug);
  },
  load(): Promise<CustomTableInfo[]> {
    const user = get(currentUser);
    loadedFor = user?.id;
    pending ??= loadCustomTables()
      .then((list) => (tables = list))
      .catch(() => {
        pending = null;
        tables = tables ?? [];
        return tables;
      });
    return pending;
  },
  /** Nach einer Änderung unter Einstellungen → Eigene Tabellen. */
  reload(): Promise<CustomTableInfo[]> {
    pending = null;
    return this.load();
  }
};
