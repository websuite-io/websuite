import { tick } from 'svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import type { SideItem } from './sideList.ts';

/**
 * Was die Seitenleiste nach einem Verschieben ansagt (für Vorleseanwendungen) - eine Stelle für
 * Leiste und Handy-Reihe, damit die Ansage nicht doppelt kommt. Gezeigt in `aria-live` von
 * `AppSidebarLayout` (bzw. `SideList` ohne umgebendes Layout).
 */
export const sideAnnouncement = $state({ text: '' });

/**
 * Eine Zeile verschieben: der Seite melden, ansagen und den Fokus auf der Zeile halten (die Liste
 * wird neu geordnet, der Knoten wandert).
 */
export async function moveSideItem(
  item: SideItem,
  from: number,
  to: number,
  count: number,
  onreorder: (from: number, to: number) => void,
  list?: Element | null
) {
  onreorder(from, to);
  sideAnnouncement.text = t('shell.sideList.moved', { name: item.label, position: to + 1, count });
  await tick();
  focusSideItem(list, item.id);
}

/** Den Link einer Zeile fokussieren - innerhalb einer Liste, denn Leiste und Handy-Reihe tragen dieselben Kennungen. */
export function focusSideItem(list: Element | null | undefined, id: string) {
  const link = list?.querySelector<HTMLElement>(`[data-side-item="${CSS.escape(id)}"]`);
  link?.focus();
}
