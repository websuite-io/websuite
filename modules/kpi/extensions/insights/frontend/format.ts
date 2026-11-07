import type { NumberColumn } from './api';

/** Zahlen und Achsenbeschriftungen aus Insights - ohne Svelte, damit es ohne Laufzeit testbar ist. */

export function toNumber(value: unknown): number | null {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value === 'string' && value.trim() !== '') {
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  }
  return null;
}

/** Eine Kennzahl wie in Insights eingestellt: Vorsatz, Nachsatz, Stellen, auf Wunsch verkürzt. */
export function formatNumber(column: Pick<NumberColumn, 'prefix' | 'suffix' | 'decimal' | 'shorten'>, value: unknown, locale: string): string {
  const n = toNumber(value);
  if (n === null) return value == null || value === '' ? '–' : String(value);
  const options: Intl.NumberFormatOptions = column.shorten
    ? { notation: 'compact', maximumFractionDigits: 1 }
    : { maximumFractionDigits: column.decimal ?? 2, minimumFractionDigits: column.decimal ?? 0 };
  return `${column.prefix}${new Intl.NumberFormat(locale, options).format(n)}${column.suffix}`;
}

/** Ein Wert in einer Zelle oder auf der Achse - Datum kurz, Zahl nach Sprache, sonst Text. */
export function formatCell(value: unknown, type: string, locale: string): string {
  if (value == null || value === '') return '–';
  if ((type === 'Date' || type === 'Datetime') && typeof value === 'string') {
    const date = new Date(value);
    if (!Number.isNaN(date.getTime())) {
      return type === 'Date'
        ? date.toLocaleDateString(locale, { day: 'numeric', month: 'short', year: '2-digit' })
        : date.toLocaleString(locale, { day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit' });
    }
  }
  if (type === 'Integer' || type === 'Decimal') {
    const n = toNumber(value);
    if (n !== null) return n.toLocaleString(locale, { maximumFractionDigits: 2 });
  }
  return String(value);
}
