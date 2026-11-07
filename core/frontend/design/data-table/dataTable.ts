/**
 * Die Datentabelle ohne Markup: Zustand, Adresse, Abfrage.
 *
 * Eine Liste beschreibt ihre Filter (`FilterDef`), die Tabelle macht daraus
 * die Leiste, die Adresse und die Schritte für `/api/db` - oder filtert im
 * Browser (`memoryQuery`), wenn die Liste klein genug ist. Entstanden aus der
 * Lead-Liste des CRM (`modules/crm/frontend/lib/leadQuery.ts`), deren Logik
 * hier allgemein steht.
 *
 * Getrennt von der Komponente, weil genau hier die Fehler stecken, die man
 * nicht sieht: ein Filter, der in der Leiste steht, aber nicht beim Server
 * ankommt, zeigt eine Liste, die stimmt aussieht und es nicht ist.
 */

export interface FilterOption {
  value: string;
  label: string;
}

interface FilterBase {
  /** Schlüssel in der Adresse - nicht `q`, `sort` oder `seite`. */
  key: string;
  /** Schon übersetzt. */
  label: string;
  /** Spalte am Server (`status`, `data.Zahlstatus`) bzw. im Browser. */
  column: string;
  /**
   * Ein Filter, zu dem ein Link führt (`/tickets?organisation=…`): steht nicht im Menü „Filter“,
   * sondern, solange er gilt, als Chip über der Liste - mit einem Kreuz, das ihn entfernt.
   */
  chip?: boolean;
}

export type FilterDef =
  /** Mehrfachauswahl: eine der Optionen. */
  | (FilterBase & { kind: 'choice'; options: FilterOption[] })
  /** Einfachauswahl; `nullValue` steht für „leer“ (etwa „niemandem zugeteilt“). */
  | (FilterBase & { kind: 'select'; options: FilterOption[]; nullValue?: string })
  /** Enthält den Text. */
  | (FilterBase & { kind: 'text' })
  /** Von/bis, beide eingeschlossen. */
  | (FilterBase & { kind: 'number' })
  | (FilterBase & { kind: 'date' })
  /** Ja/nein. */
  | (FilterBase & { kind: 'boolean' })
  /** Leer/gefüllt; `labels` benennt die beiden Fälle, wo „leer“ nicht passt („noch nie“). */
  | (FilterBase & { kind: 'empty'; labels?: { filled: string; empty: string } });

export interface Range {
  from: string;
  to: string;
}

export type FilterValue = string | string[] | Range;

export interface Sort {
  column: string;
  ascending: boolean;
}

export interface TableState {
  q: string;
  filters: Record<string, FilterValue>;
  sort: Sort;
  page: number;
}

export interface TableConfig {
  filters: FilterDef[];
  /** Spalten, nach denen sortiert werden darf. */
  sortable: string[];
  defaultSort: Sort;
  pageSize: number;
}

export const RESERVED = ['q', 'sort', 'seite'];

export function emptyState(config: TableConfig): TableState {
  return { q: '', filters: {}, sort: { ...config.defaultSort }, page: 0 };
}

export function isRange(value: FilterValue | undefined): value is Range {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Ob ein Filter etwas einschränkt. */
export function isActive(value: FilterValue | undefined): boolean {
  if (value === undefined) return false;
  if (Array.isArray(value)) return value.length > 0;
  if (isRange(value)) return Boolean(value.from || value.to);
  return value !== '';
}

/** Wie viele Filter gelten - mit `config` nur die des Menüs, ohne die Chips. */
export function activeCount(state: TableState, config?: TableConfig): number {
  const chips = new Set(config?.filters.filter((def) => def.chip).map((def) => def.key) ?? []);
  return Object.entries(state.filters).filter(([key, value]) => !chips.has(key) && isActive(value)).length;
}

export interface Chip {
  def: FilterDef;
  /** Was im Chip steht, schon übersetzt: die Option, sonst der Wert selbst. */
  label: string;
}

/** Die Filter mit `chip`, die gerade gelten - in der Reihenfolge von `config`. */
export function activeChips(state: TableState, config: TableConfig): Chip[] {
  return config.filters
    .filter((def) => def.chip && isActive(state.filters[def.key]))
    .map((def) => {
      const value = state.filters[def.key];
      const values = Array.isArray(value) ? value : isRange(value) ? [`${value.from}–${value.to}`] : [value as string];
      const options = 'options' in def ? def.options : [];
      return { def, label: values.map((v) => options.find((o) => o.value === v)?.label ?? v).join(', ') };
    });
}

/** „Filter zurücksetzen“ im Menü: die Filter des Menüs leeren, die Chips bleiben. */
export function withoutMenuFilters(state: TableState, config: TableConfig): TableState {
  const chips = new Set(config.filters.filter((def) => def.chip).map((def) => def.key));
  return { ...state, filters: Object.fromEntries(Object.entries(state.filters).filter(([key]) => chips.has(key))), page: 0 };
}

/** Ein Filter gesetzt (oder gelöscht) - die anderen bleiben. */
export function withFilter(state: TableState, key: string, value: FilterValue | undefined): TableState {
  const filters = { ...state.filters };
  if (value === undefined || !isActive(value)) delete filters[key];
  else filters[key] = value;
  return { ...state, filters, page: 0 };
}

// --- Adresse -----------------------------------------------------------------

/** Der Zustand in der Adresszeile - damit Zurück, Neuladen und Teilen ihn behalten. */
export function toSearchParams(state: TableState, config: TableConfig): URLSearchParams {
  const p = new URLSearchParams();
  if (state.q) p.set('q', state.q);
  for (const def of config.filters) {
    const value = state.filters[def.key];
    if (!isActive(value)) continue;
    if (Array.isArray(value)) value.forEach((v) => p.append(def.key, v));
    else if (isRange(value)) p.set(def.key, `${value.from}..${value.to}`);
    else p.set(def.key, value as string);
  }
  const d = config.defaultSort;
  if (state.sort.column !== d.column || state.sort.ascending !== d.ascending) {
    p.set('sort', `${state.sort.column}.${state.sort.ascending ? 'asc' : 'desc'}`);
  }
  if (state.page) p.set('seite', String(state.page + 1));
  return p;
}

/** Liest nur - auch `page.url.searchParams`, das seit SvelteKit 3 schreibgeschützt ist. */
export function fromSearchParams(
  p: Pick<URLSearchParams, 'get' | 'getAll' | 'has'>,
  config: TableConfig
): TableState {
  const state = emptyState(config);
  state.q = p.get('q') ?? '';
  for (const def of config.filters) {
    if (!p.has(def.key)) continue;
    if (def.kind === 'choice') {
      const known = new Set(def.options.map((o) => o.value));
      const values = p.getAll(def.key).filter((v) => known.has(v));
      if (values.length) state.filters[def.key] = values;
    } else if (def.kind === 'number' || def.kind === 'date') {
      const [from = '', to = ''] = (p.get(def.key) ?? '').split('..');
      if (from || to) state.filters[def.key] = { from, to };
    } else {
      const value = p.get(def.key) ?? '';
      if (value) state.filters[def.key] = value;
    }
  }
  const sort = p.get('sort') ?? '';
  const cut = sort.lastIndexOf('.');
  const column = cut > 0 ? sort.slice(0, cut) : '';
  if (config.sortable.includes(column)) {
    state.sort = { column, ascending: sort.slice(cut + 1) !== 'desc' };
  }
  const page = Number(p.get('seite'));
  state.page = Number.isInteger(page) && page > 1 ? page - 1 : 0;
  return state;
}

// --- Abfrage am Server ---------------------------------------------------------

/** Die Schritte für den Abfrage-Builder von `db.from(...)`, in der Reihenfolge, in der sie gelten. */
export type Step =
  | { op: 'search'; value: string }
  | { op: 'in'; column: string; value: string[] }
  | { op: 'eq' | 'neq'; column: string; value: string | boolean | null }
  | { op: 'gte' | 'lte' | 'lt' | 'ilike'; column: string; value: string }
  | { op: 'order'; column: string; ascending: boolean }
  | { op: 'range'; from: number; to: number };

/** Bis-Datum eingeschlossen: auch ein Zeitpunkt am Abend dieses Tages zählt noch. */
export function endOfDay(date: string): string {
  return /^\d{4}-\d{2}-\d{2}$/.test(date) ? `${date}T23:59:59.999` : date;
}

export function filterSteps(def: FilterDef, value: FilterValue | undefined): Step[] {
  if (!isActive(value)) return [];
  const column = def.column;
  switch (def.kind) {
    case 'choice':
      return [{ op: 'in', column, value: [...(value as string[])] }];
    case 'select':
      return [{ op: 'eq', column, value: value === def.nullValue ? null : (value as string) }];
    case 'text':
      return [{ op: 'ilike', column, value: value as string }];
    case 'number':
    case 'date': {
      const { from, to } = value as Range;
      const steps: Step[] = [];
      if (from) steps.push({ op: 'gte', column, value: from });
      if (to) steps.push({ op: 'lte', column, value: def.kind === 'date' ? endOfDay(to) : to });
      return steps;
    }
    case 'boolean':
      return [{ op: 'eq', column, value: value === 'true' }];
    case 'empty':
      return [{ op: value === 'empty' ? 'eq' : 'neq', column, value: null }];
  }
}

export function toSteps(state: TableState, config: TableConfig): Step[] {
  const steps: Step[] = [];
  if (state.q.trim()) steps.push({ op: 'search', value: state.q.trim() });
  for (const def of config.filters) steps.push(...filterSteps(def, state.filters[def.key]));
  steps.push({ op: 'order', column: state.sort.column, ascending: state.sort.ascending });
  const from = state.page * config.pageSize;
  steps.push({ op: 'range', from, to: from + config.pageSize - 1 });
  return steps;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Builder = any;

/** Die Schritte auf einen Builder von `db.from(...)` anwenden. */
export function applySteps(query: Builder, steps: Step[]): Builder {
  for (const step of steps) {
    switch (step.op) {
      case 'search':
        query = query.search(step.value);
        break;
      case 'in':
        query = query.in(step.column, step.value);
        break;
      case 'order':
        query = query.order(step.column, { ascending: step.ascending });
        break;
      case 'range':
        query = query.range(step.from, step.to);
        break;
      default:
        query = query[step.op](step.column, step.value);
    }
  }
  return query;
}

// --- Abfrage im Browser --------------------------------------------------------

function empty(value: unknown) {
  return value === undefined || value === null || value === '' || (Array.isArray(value) && !value.length);
}

function compare(a: unknown, b: unknown): number {
  if (empty(a)) return empty(b) ? 0 : 1; // Leeres immer ans Ende
  if (empty(b)) return -1;
  if (typeof a === 'number' && typeof b === 'number') return a - b;
  return String(a).localeCompare(String(b), undefined, { numeric: true });
}

function matches(def: FilterDef, filter: FilterValue, value: unknown): boolean {
  switch (def.kind) {
    case 'choice':
      return (filter as string[]).some((option) =>
        Array.isArray(value) ? value.map(String).includes(option) : String(value ?? '').split(', ').includes(option)
      );
    case 'select':
      return filter === def.nullValue ? empty(value) : String(value ?? '') === filter;
    case 'text':
      return String(value ?? '').toLowerCase().includes((filter as string).toLowerCase());
    case 'number': {
      const { from, to } = filter as Range;
      if (empty(value)) return false;
      const n = Number(value);
      return (!from || n >= Number(from)) && (!to || n <= Number(to));
    }
    case 'date': {
      const { from, to } = filter as Range;
      if (empty(value)) return false;
      const d = String(value);
      return (!from || d >= from) && (!to || d <= endOfDay(to));
    }
    case 'boolean':
      return Boolean(value) === (filter === 'true');
    case 'empty':
      return empty(value) === (filter === 'empty');
  }
}

/**
 * Suchen, filtern, sortieren und blättern im Browser - für Listen, die ganz
 * geladen sind. `get(row, column)` liest eine Spalte, `text(row)` ist das, was
 * die Suche durchsucht.
 */
export function memoryQuery<T>(
  rows: T[],
  state: TableState,
  config: TableConfig,
  get: (row: T, column: string) => unknown,
  text: (row: T) => string
): { rows: T[]; total: number } {
  const needle = state.q.trim().toLowerCase();
  let result = needle ? rows.filter((row) => text(row).toLowerCase().includes(needle)) : rows;
  for (const def of config.filters) {
    const filter = state.filters[def.key];
    if (isActive(filter)) result = result.filter((row) => matches(def, filter as FilterValue, get(row, def.column)));
  }
  const { column, ascending } = state.sort;
  result = [...result].sort((a, b) => {
    const order = compare(get(a, column), get(b, column));
    return ascending || empty(get(a, column)) || empty(get(b, column)) ? order : -order;
  });
  const from = state.page * config.pageSize;
  return { rows: result.slice(from, from + config.pageSize), total: result.length };
}
