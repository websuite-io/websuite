/**
 * Verschieben in einer Liste - mit der Maus (`dropIndex`), mit Alt + Pfeil (`keyIndex`) und als neue
 * Liste (`reorder`). Eine Quelle für die Seitenleiste (`shell/sideList.ts`) und den Blockeditor.
 */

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
