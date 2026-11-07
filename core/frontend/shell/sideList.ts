import type { LucideIcon } from '@lucide/svelte';

/**
 * Die Einträge der Seitenliste (`SideList.svelte`) - hier und nicht in der
 * Komponente, damit sie ohne Svelte-Datei importierbar sind.
 */

export interface SideItem {
  id: string;
  label: string;
  href: string;
  /**
   * Ein lucide-Symbol. Weit typisiert, weil die Icons noch Klassenkomponenten
   * aus Svelte 4 sind - wie bei `ToggleOption`.
   */
  icon: LucideIcon;
  /** Der Punkt rechts: hier ist etwas geändert und noch nicht gespeichert. */
  dot?: boolean;
  locked?: boolean;
  lockedHint?: string;
  /** Eine Zahl rechts, etwa fällige Einträge. Null und 0 zeigen nichts. */
  count?: number | null;
  /** Führt aus der App hinaus (neuer Tab, Symbol ↗). */
  external?: boolean;
  /**
   * Eigene Einträge im ⋯-Menü der Zeile (bei Hover/Fokus sichtbar, am Touchgerät immer; Rechtsklick
   * und langes Tippen öffnen dasselbe Menü). Ohne `menu`, `onrename` und `onreorder` der Gruppe gibt
   * es kein Menü.
   */
  menu?: SideMenuEntry[];
  /** Umbenennen direkt in der Zeile („Umbenennen“ im Menü, F2); bekommt den neuen, getrimmten Namen. */
  onrename?: (label: string) => void;
  /** Höchstlänge beim Umbenennen (Standard 120). */
  maxLength?: number;
}

/** Ein Eintrag im ⋯-Menü einer Zeile der Seitenleiste. */
export interface SideMenuEntry {
  label: string;
  icon?: LucideIcon;
  onselect: () => void;
  disabled?: boolean;
  /** Rot, etwa „Entfernen“ - steht am Ende, mit Trennlinie davor. */
  destructive?: boolean;
}

/** Einträge unter einer Zwischenüberschrift - die Gruppen einer Seitenleiste. */
export interface SideGroup {
  label?: string;
  items: SideItem[];
  /**
   * Sortieren der Gruppe: Ziehen mit der Maus, Alt + Pfeil hoch/runter und „Nach oben/unten“ im
   * Menü. Bekommt die alte und die neue Stelle; die Seite ordnet ihre Daten selbst um.
   */
  onreorder?: (from: number, to: number) => void;
}

/** Hat eine Zeile ein ⋯-Menü? */
export function hasMenu(item: SideItem, reorder: boolean): boolean {
  return !item.locked && Boolean(item.menu?.length || item.onrename || reorder);
}

/**
 * Wohin eine Zeile beim Ablegen wandert: `over` ist die Zeile darunter, `after`, ob die Maus in ihrer
 * unteren Hälfte steht. `null`, wenn sich nichts ändert.
 */
export function dropIndex(from: number, over: number, after: boolean): number | null {
  let to = over + (after ? 1 : 0);
  if (to > from) to -= 1;
  return to === from ? null : to;
}

/** Die neue Stelle bei Alt + Pfeil, `null` am Rand oder bei anderen Tasten. */
export function keyIndex(key: string, index: number, count: number): number | null {
  const to = key === 'ArrowUp' ? index - 1 : key === 'ArrowDown' ? index + 1 : -1;
  return to >= 0 && to < count ? to : null;
}

/** Ein Element von `from` nach `to` verschieben (neue Liste). */
export function reorder<T>(items: T[], from: number, to: number): T[] {
  if (from === to || from < 0 || to < 0 || from >= items.length || to >= items.length) return items;
  const next = [...items];
  const [moved] = next.splice(from, 1);
  next.splice(to, 0, moved);
  return next;
}

/**
 * Der Eintrag, zu dem eine Adresse gehört - der längste passende `href`. Für Einträge, die ein
 * Layout nicht selbst kennt (`sideGroups` von Erweiterungen); `null`, wenn keiner passt.
 */
export function activeItemId(groups: SideGroup[], pathname: string): string | null {
  let treffer: SideItem | null = null;
  for (const item of groups.flatMap((g) => g.items)) {
    if (item.external) continue;
    const href = item.href.split('?')[0];
    if ((pathname === href || pathname.startsWith(href + '/')) && (!treffer || href.length > treffer.href.length)) {
      treffer = item;
    }
  }
  return treffer?.id ?? null;
}

