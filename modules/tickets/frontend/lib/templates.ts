/** Textbausteine im Antwortfeld (Ticket 0.6) - Suche und „/kürzel“, ohne Markup prüfbar. */

import type { TicketTemplate } from './api';

/** Steht im Feld nur „/etwas“ (ohne Leerzeichen, ohne Umbruch)? Dann die Suche danach, sonst `null`. */
export function shortcutQuery(value: string): string | null {
  const match = /^\/([^\s/]{0,30})$/.exec(value ?? '');
  return match ? match[1] : null;
}

/** Erst die mit genau diesem Kürzel, dann die, deren Kürzel oder Name den Text enthält. */
export function matchTemplates(items: TicketTemplate[], query: string): TicketTemplate[] {
  const q = query.trim().toLowerCase();
  if (!q) return items;
  const exact = items.filter((item) => item.shortcut === q);
  const rest = items.filter(
    (item) => item.shortcut !== q && (item.shortcut.includes(q) || item.name.toLowerCase().includes(q))
  );
  return [...exact, ...rest];
}
