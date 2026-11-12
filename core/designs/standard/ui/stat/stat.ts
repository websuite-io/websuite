/**
 * Was eine Kennzahl über ihre Veränderung sagt - ohne Svelte, damit es ohne Laufzeit testbar ist.
 *
 * Gebraucht von `stat.svelte` und von jedem, der eine Veränderung selbst ausrechnet (KPI,
 * Webseiten, Widgets). Vorher hatte jede Seite ihr eigenes `change()` und ihre eigenen Farben.
 */

/** Was besser ist: mehr (Besucher, Leads) oder weniger (Absprünge, offene Tickets). */
export type Better = 'up' | 'down';

/** Wie die Veränderung zu lesen ist. */
export type Tone = 'good' | 'bad' | 'neutral';

/** Veränderung in Prozent, gerundet - `null`, wenn es keinen Vergleich gibt (vorher 0 oder unbekannt). */
export function change(current: number | null | undefined, previous: number | null | undefined): number | null {
  if (current == null || !previous) return null;
  return Math.round(((current - previous) / previous) * 100);
}

/** Gut, schlecht oder gleich - je nachdem, ob mehr oder weniger besser ist. */
export function tone(delta: number | null | undefined, better: Better = 'up'): Tone {
  if (delta == null || delta === 0) return 'neutral';
  return delta > 0 === (better === 'up') ? 'good' : 'bad';
}

/** „+24 %“, „−3 %“, „±0 %“, ohne Vergleich „–“. Zahlen nach `locale`. */
export function formatDelta(delta: number | null | undefined, locale = 'de'): string {
  if (delta == null) return '–';
  const number = new Intl.NumberFormat(locale).format(Math.abs(delta));
  const sign = delta > 0 ? '+' : delta < 0 ? '−' : '±';
  return `${sign}${number} %`;
}

/** Die Textfarbe zum Ton - für eine Veränderung ohne Chip, etwa in einer Tabellenzelle. */
export const TONE_TEXT: Record<Tone, string> = {
  good: 'text-success-subtle-foreground',
  bad: 'text-destructive',
  neutral: 'text-muted-foreground'
};
