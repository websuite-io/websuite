import { loadInsights, type Insight } from './api';

/**
 * Die gespeicherten Auswertungen - einmal geladen, geteilt von Seitenleiste und Widget-Auswahl.
 * `refresh()` nach Speichern oder Löschen.
 */
let list = $state<Insight[] | null>(null);
let pending: Promise<void> | null = null;

export const insights = {
  get all(): Insight[] {
    if (list === null && !pending && typeof window !== 'undefined') void this.refresh();
    return list ?? [];
  },
  get loaded(): boolean {
    return list !== null;
  },
  refresh(): Promise<void> {
    pending = loadInsights()
      .then((found) => {
        list = found;
      })
      .catch(() => {
        list = [];
      })
      .finally(() => {
        pending = null;
      });
    return pending;
  }
};
