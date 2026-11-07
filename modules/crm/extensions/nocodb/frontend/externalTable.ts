import type { FilterDef, TableConfig } from '#core/design/data-table/dataTable.ts';
import type { ExternalColumn } from './data';

/**
 * Eine gespiegelte NocoDB-Tabelle als Datentabelle: Filter und Sortierung aus
 * den Spaltentypen von NocoDB. Gefiltert wird am Server, in `data` (`Table.json_filter`).
 */

const NUMBER = new Set(['Number', 'Decimal', 'Currency', 'Percent', 'Rating', 'Duration', 'AutoNumber']);
const DATE = new Set(['Date', 'DateTime', 'CreatedTime', 'LastModifiedTime']);
/** Verwaltungsspalten - stehen in der Zeile, aber nicht in der Leiste. */
export const HIDDEN = new Set(['Id', 'CreatedAt', 'UpdatedAt']);

export function filterFor(column: ExternalColumn, index: number): FilterDef {
  // Schlüssel in der Adresse: kurz und ohne Leerzeichen, eindeutig über die Stelle.
  const base = { key: `f${index}`, label: column.title, column: `data.${column.title}` };
  if (column.type === 'SingleSelect' && column.options?.length) {
    return { ...base, kind: 'choice', options: column.options.map((o) => ({ value: o, label: o })) };
  }
  if (NUMBER.has(column.type)) return { ...base, kind: 'number' };
  if (DATE.has(column.type)) return { ...base, kind: 'date' };
  if (column.type === 'Checkbox') return { ...base, kind: 'boolean' };
  return { ...base, kind: 'text' };
}

export function externalTableConfig(columns: ExternalColumn[]): TableConfig {
  const shown = columns.filter((c) => !HIDDEN.has(c.title));
  return {
    filters: shown.map((c) => filterFor(c, columns.indexOf(c))),
    sortable: ['title', 'updated_at', ...columns.map((c) => `data.${c.title}`)],
    defaultSort: { column: 'title', ascending: true },
    pageSize: 50
  };
}
