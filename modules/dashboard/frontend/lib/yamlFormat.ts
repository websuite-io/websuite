import { Document, LineCounter, parseDocument, YAMLMap } from 'yaml';
import { safeHref } from '#core/design/safeHref.ts';
import {
  clampSize,
  WIDGET_SIZES,
  type GridSize,
  type RegisteredWidget,
  type WidgetConfigField,
  type WidgetSchemaField
} from '#core/shell/widgets.ts';
import { newId, sizeName, type Board, type DashboardState, type Placement } from './layout';

/**
 * Das Dashboard als YAML (Dashboard 0.3) - rein, ohne Runes, damit es prüfbar bleibt.
 *
 *     version: 1
 *     pages:
 *       - name: Übersicht
 *         widgets:
 *           - type: dashboard.links.bookmarks   # Modul.Widget, wie im Katalog
 *             size: m                     # s · m · l, oder Breite×Höhe: 6x4
 *             title: Business
 *             groups: [...]               # die Einstellungen, flach neben type/size/title
 *
 * Ein Import nimmt nur, was die Definition des Widgets kennt (`configSchema`, sonst die Felder
 * aus `config`, sonst nur einfache Werte), Adressen nur durch `safeHref`, Geheimnisse
 * (`secret: true`) nie - weder hinaus noch herein. Eine Datei von Glance (`glance.yml`) wird
 * erkannt und auf die Widgets der WebSuite abgebildet. Der Server prüft beim Speichern noch
 * einmal Form und Grenzen (`backend/state.py`) - jeder Weg gleich.
 */

/** Grösser liest der Import nicht - eine Anordnung ist ein paar Kilobyte. */
export const YAML_MAX_BYTES = 256 * 1024;

/** Die Grenzen einer Anordnung - dieselben prüft der Server (`backend/state.py`). */
export const LIMITS = {
  pages: 20,
  widgets: 60,
  name: 80,
  title: 120,
  string: 2000,
  list: 200,
  depth: 5,
  aliases: 20
} as const;

/** Was im Bericht steht: ein Schlüssel für `t()` mit seinen Werten, wo möglich mit Zeile. */
export interface Message {
  key: string;
  params?: Record<string, string | number>;
  line?: number;
}

/** Ein Widget, das nicht übernommen wird - mit Seite, Typ und Grund. */
export interface Skipped extends Message {
  page: string;
  type: string;
}

export interface PreviewPage {
  name: string;
  widgets: { type: string; title: string }[];
}

export interface ImportReport {
  format: 'websuite' | 'glance';
  boards: Board[];
  skipped: Skipped[];
  /** Was übernommen wurde, aber nicht ganz: Felder, Platzhalter, Grössen. */
  notes: Message[];
}

export type ImportResult = { ok: true; report: ImportReport } | { ok: false; error: Message };

export interface ImportContext {
  /** Was dieses Konto hinzufügen darf (der Katalog). */
  widgets: RegisteredWidget[];
  /** Die Module, die gerade eingeschaltet sind - für „Modul nicht installiert oder aus“. */
  modules?: Iterable<string>;
  /** Der Name einer Seite ohne Namen. */
  pageName?: (index: number) => string;
  /**
   * Beim Bearbeiten als Text: Widgets dieser Typen bleiben stehen, auch wenn sie gerade nicht
   * verfügbar sind - sie stehen schon auf dem Dashboard, ihr Modul ist vielleicht nur aus. Ein
   * neuer unbekannter Typ (ein Tippfehler) steht dagegen im Bericht.
   */
  keepTypes?: Iterable<string>;
}

/** Eine Seite ohne Namen bekommt einen - nie leer. */
const defaultPageName = (i: number) => `Seite ${i + 1}`;

/** Felder, die neben den Einstellungen stehen und nie eine Einstellung sind. */
const RESERVED = new Set(['type', 'size', 'title']);

/** `modul.widget` oder `modul.erweiterung.widget` - Kleinbuchstaben, Ziffern, `_`, `-`. */
const TYPE_PATTERN = /^[a-z][a-z0-9_-]*(\.[a-z0-9_-]+){1,3}$/;

const SIZE_ALIASES: Record<string, GridSize> = {
  s: WIDGET_SIZES.s,
  small: WIDGET_SIZES.s,
  m: WIDGET_SIZES.m,
  medium: WIDGET_SIZES.m,
  l: WIDGET_SIZES.l,
  large: WIDGET_SIZES.l,
  full: WIDGET_SIZES.l,
  wide: { w: 6, h: 2 },
  tall: { w: 3, h: 4 }
};

// --- Schema ------------------------------------------------------------------

function fromDialogField(field: WidgetConfigField): WidgetSchemaField {
  switch (field.type) {
    case 'number':
      return { type: 'number', min: field.min, max: field.max };
    case 'boolean':
      return { type: 'boolean' };
    case 'select':
      return { type: 'string', options: Array.isArray(field.options) ? field.options.map((o) => o.value) : undefined };
    default:
      return { type: 'string' };
  }
}

/**
 * Welche Einstellungen eine Datei setzen darf: `configSchema`, sonst die Felder des Dialogs,
 * sonst `null` - dann nur einfache Werte.
 */
export function schemaOf(widget: Pick<RegisteredWidget, 'config' | 'configSchema'>): Record<string, WidgetSchemaField> | null {
  if (widget.configSchema) return widget.configSchema;
  if (widget.config?.length) return Object.fromEntries(widget.config.map((f) => [f.key, fromDialogField(f)]));
  return null;
}

type Clean = { ok: true; value: unknown } | { ok: false; reason: string };

const isPlain = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === 'object' && !Array.isArray(v) && Object.getPrototypeOf(v) === Object.prototype;

/** Ein Wert nach seinem Feld - oder der Grund, warum nicht. Geheimnisse sind schon vorher weg. */
function cleanValue(value: unknown, field: WidgetSchemaField, depth: number, notes: Message[], where: string): Clean {
  if (depth > LIMITS.depth) return { ok: false, reason: 'dashboard.yaml.reason.tooDeep' };
  switch (field.type) {
    case 'string': {
      if (typeof value === 'number' || typeof value === 'boolean') value = String(value);
      if (typeof value !== 'string') return { ok: false, reason: 'dashboard.yaml.reason.notText' };
      if (value.length > (field.max ?? LIMITS.string)) return { ok: false, reason: 'dashboard.yaml.reason.tooLong' };
      if (value.includes('${')) return { ok: false, reason: 'dashboard.yaml.reason.placeholder' };
      if (field.options && !field.options.includes(value)) return { ok: false, reason: 'dashboard.yaml.reason.notOption' };
      return { ok: true, value };
    }
    case 'url': {
      if (typeof value !== 'string') return { ok: false, reason: 'dashboard.yaml.reason.notText' };
      const trimmed = value.trim();
      if (trimmed.includes('${')) return { ok: false, reason: 'dashboard.yaml.reason.placeholder' };
      if (trimmed.length > LIMITS.string || !safeHref(trimmed)) return { ok: false, reason: 'dashboard.yaml.reason.badUrl' };
      return { ok: true, value: trimmed };
    }
    case 'number': {
      const n = typeof value === 'string' && value.trim() !== '' ? Number(value) : value;
      if (typeof n !== 'number' || !Number.isFinite(n)) return { ok: false, reason: 'dashboard.yaml.reason.notNumber' };
      if ((field.min !== undefined && n < field.min) || (field.max !== undefined && n > field.max)) {
        return { ok: false, reason: 'dashboard.yaml.reason.outOfRange' };
      }
      return { ok: true, value: n };
    }
    case 'boolean':
      return typeof value === 'boolean' ? { ok: true, value } : { ok: false, reason: 'dashboard.yaml.reason.notBoolean' };
    case 'list': {
      if (!Array.isArray(value)) return { ok: false, reason: 'dashboard.yaml.reason.notList' };
      if (value.length > (field.max ?? LIMITS.list)) return { ok: false, reason: 'dashboard.yaml.reason.tooMany' };
      const out: unknown[] = [];
      value.forEach((item, i) => {
        const c = cleanValue(item, field.of, depth + 1, notes, `${where}[${i + 1}]`);
        if (c.ok) out.push(c.value);
        else notes.push({ key: 'dashboard.yaml.note.field', params: { field: `${where}[${i + 1}]`, reason: c.reason } });
      });
      return { ok: true, value: out };
    }
    case 'object': {
      if (!isPlain(value)) return { ok: false, reason: 'dashboard.yaml.reason.notObject' };
      return { ok: true, value: cleanFields(value, field.fields, depth + 1, notes, where) };
    }
  }
}

/** Nur bekannte Felder, jedes nach seinem Typ; was fehlt oder falsch ist, steht im Bericht. */
function cleanFields(
  data: Record<string, unknown>,
  schema: Record<string, WidgetSchemaField>,
  depth: number,
  notes: Message[],
  where: string
): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(data)) {
    const field = Object.hasOwn(schema, key) ? schema[key] : undefined;
    const name = where ? `${where}.${key}` : key;
    if (!field) {
      notes.push({ key: 'dashboard.yaml.note.field', params: { field: name, reason: 'dashboard.yaml.reason.unknownField' } });
      continue;
    }
    if (field.secret) {
      notes.push({ key: 'dashboard.yaml.note.field', params: { field: name, reason: 'dashboard.yaml.reason.secret' } });
      continue;
    }
    if (value === null || value === undefined) continue;
    const c = cleanValue(value, field, depth, notes, name);
    if (c.ok) out[key] = c.value;
    else notes.push({ key: 'dashboard.yaml.note.field', params: { field: name, reason: c.reason } });
  }
  return out;
}

/** Ohne Schema: Text, Zahl, ja/nein und Listen davon - nichts Verschachteltes. */
function cleanSimple(data: Record<string, unknown>, notes: Message[]): Record<string, unknown> {
  const simple = (v: unknown) =>
    typeof v === 'boolean' ||
    (typeof v === 'number' && Number.isFinite(v)) ||
    (typeof v === 'string' && v.length <= LIMITS.string && !v.includes('${'));
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(data)) {
    if (value === null || value === undefined) continue;
    // Kein `__proto__` und Co. als Feld - es würde den Prototyp setzen statt eines Werts.
    if (key.length > 64 || key === '__proto__' || key === 'constructor' || key === 'prototype') continue;
    if (simple(value) || (Array.isArray(value) && value.length <= LIMITS.list && value.every(simple))) out[key] = value;
    else notes.push({ key: 'dashboard.yaml.note.field', params: { field: key, reason: 'dashboard.yaml.reason.notSimple' } });
  }
  return out;
}

/** Die Einstellungen eines Widgets aus einer Datei - der Titel ist immer erlaubt. */
export function cleanConfig(
  widget: RegisteredWidget | undefined,
  data: Record<string, unknown>,
  notes: Message[]
): Record<string, unknown> {
  const { title, ...rest } = data;
  const schema = widget ? schemaOf(widget) : null;
  const config = schema ? cleanFields(rest, schema, 0, notes, '') : cleanSimple(rest, notes);
  if (typeof title === 'string' && title.trim()) {
    const reason = title.includes('${')
      ? 'dashboard.yaml.reason.placeholder'
      : title.length > LIMITS.title
        ? 'dashboard.yaml.reason.tooLong'
        : '';
    if (reason) notes.push({ key: 'dashboard.yaml.note.field', params: { field: 'title', reason } });
    else config.title = title.trim();
  }
  return config;
}

// --- Export ------------------------------------------------------------------

/** Ein Wert für die Datei - ohne Geheimnisse, auch in Listen und Gruppen. */
function exportValue(value: unknown, field: WidgetSchemaField | undefined, hidden: string[], name: string): unknown {
  if (!field) return value;
  if (field.type === 'list' && Array.isArray(value)) return value.map((v, i) => exportValue(v, field.of, hidden, `${name}[${i + 1}]`));
  if (field.type === 'object' && isPlain(value)) {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value)) {
      const f = Object.hasOwn(field.fields, k) ? field.fields[k] : undefined;
      if (!f) continue;
      if (f.secret) hidden.push(`${name}.${k}`);
      else out[k] = exportValue(v, f, hidden, `${name}.${k}`);
    }
    return out;
  }
  return value;
}

function sizeText(p: GridSize): string {
  return sizeName(p) ?? `${p.w}x${p.h}`;
}

/** Ein Widget, wie es in der Datei steht, und die Namen der Geheimnisse, die fehlen. */
export function exportWidget(p: Placement, widget: RegisteredWidget | undefined): { data: Record<string, unknown>; hidden: string[] } {
  const data: Record<string, unknown> = { type: p.type, size: sizeText(p) };
  const config = p.config ?? {};
  if (typeof config.title === 'string' && config.title) data.title = config.title;
  const hidden: string[] = [];
  // Ein Widget, das hier niemand kennt (Modul aus): ohne Einstellungen - welche davon geheim
  // sind, weiss nur seine Definition.
  if (!widget) return { data, hidden };
  const schema = schemaOf(widget);
  const rest = Object.entries(config).filter(([k]) => !RESERVED.has(k));
  if (schema) {
    for (const [key, value] of rest) {
      const field = Object.hasOwn(schema, key) ? schema[key] : undefined;
      if (!field || value === undefined || value === null) continue;
      if (field.secret) hidden.push(key);
      else data[key] = exportValue(value, field, hidden, key);
    }
  } else {
    Object.assign(data, cleanSimple(Object.fromEntries(rest), []));
  }
  return { data, hidden };
}

/**
 * Das Dashboard als Text - alle Seiten oder nur die mit `only`. Geheimnisse stehen nicht drin,
 * nur ihre Namen als Kommentar über dem Widget.
 */
export function exportYaml(state: DashboardState, widgets: Map<string, RegisteredWidget>, only?: string): string {
  const boards = only ? state.boards.filter((b) => b.id === only) : state.boards;
  const hiddenOf: string[][] = [];
  const pages = boards.map((b) => ({
    name: b.name,
    widgets: b.widgets.map((p) => {
      const { data, hidden } = exportWidget(p, widgets.get(p.type));
      hiddenOf.push(hidden);
      return data;
    })
  }));
  const doc = new Document({ version: 1, pages });
  // Die Namen der Geheimnisse, die nicht mitkommen - als Kommentar am Widget.
  let i = 0;
  const pagesNode = doc.get('pages') as { items: YAMLMap[] };
  for (const page of pagesNode.items) {
    const list = page.get('widgets') as { items: YAMLMap[] } | undefined;
    for (const item of list?.items ?? []) {
      const hidden = hiddenOf[i++];
      if (hidden?.length) item.commentBefore = ` nicht exportiert (geheim): ${hidden.join(', ')}`;
    }
  }
  return doc.toString({ lineWidth: 0 });
}

// --- Import ------------------------------------------------------------------

type Path = (string | number)[];

interface RawWidget {
  data: Record<string, unknown>;
  path: Path;
  /** Der Typ in Glance, wenn das Widget aus einer Glance-Datei kommt. */
  glance?: string;
}

interface RawPage {
  name: unknown;
  path: Path;
  widgets: RawWidget[];
}

/** Die Zeile eines Knotens im Dokument - für Bericht und Fehler. */
function lineFinder(doc: Document, lines: LineCounter) {
  return (path: Path): number | undefined => {
    const node = doc.getIn(path, true) as { range?: [number, number, number] } | undefined;
    const offset = node?.range?.[0];
    return offset === undefined ? undefined : lines.linePos(offset).line;
  };
}

function fail(key: string, params?: Record<string, string | number>, line?: number): ImportResult {
  return { ok: false, error: { key, params, line } };
}

/** Die Fehler des Parsers in Worten des Nutzers - sein eigener Text ist englisch und technisch. */
const SYNTAX_REASONS: Record<string, string> = {
  DUPLICATE_KEY: 'dashboard.yaml.syntax.duplicate',
  BAD_INDENT: 'dashboard.yaml.syntax.indent',
  TAB_AS_INDENT: 'dashboard.yaml.syntax.tab',
  MISSING_CHAR: 'dashboard.yaml.syntax.missing',
  BLOCK_AS_IMPLICIT_KEY: 'dashboard.yaml.syntax.colon',
  MULTILINE_IMPLICIT_KEY: 'dashboard.yaml.syntax.colon',
  UNEXPECTED_TOKEN: 'dashboard.yaml.syntax.unexpected',
  BAD_SCALAR_START: 'dashboard.yaml.syntax.quote',
  MULTIPLE_DOCS: 'dashboard.yaml.syntax.docs'
};

/** Ein Satz aus dem Bericht in der Sprache, die gilt - der Grund darin ist selbst ein Schlüssel. */
export function describe(m: Message, translate: (key: string, params?: Record<string, string | number>) => string): string {
  const params = { ...(m.params ?? {}) };
  if (typeof params.reason === 'string') params.reason = translate(params.reason);
  return translate(m.key, params);
}

/** Text lesen - begrenzt, ohne Tags, mit wenigen Aliasen. */
function readYaml(text: string): { ok: true; data: unknown; line: (p: Path) => number | undefined } | { ok: false; result: ImportResult } {
  if (new TextEncoder().encode(text).length > YAML_MAX_BYTES) {
    return { ok: false, result: fail('dashboard.yaml.error.tooLarge', { max: YAML_MAX_BYTES / 1024 }) };
  }
  const lines = new LineCounter();
  const doc = parseDocument(text, { lineCounter: lines, prettyErrors: true, uniqueKeys: true, schema: 'core', merge: false });
  const error = doc.errors[0];
  if (error) {
    return {
      ok: false,
      result: fail(
        'dashboard.yaml.error.syntax',
        { column: error.linePos?.[0]?.col ?? 1, reason: SYNTAX_REASONS[error.code] ?? 'dashboard.yaml.syntax.other' },
        error.linePos?.[0]?.line
      )
    };
  }
  // Tags (`!include`, `!!js/function`) gibt es hier nicht - die Datei beschreibt nur.
  const tag = doc.warnings.find((w) => w.code === 'TAG_RESOLVE_FAILED') ?? doc.warnings[0];
  if (tag) return { ok: false, result: fail('dashboard.yaml.error.tag', {}, tag.linePos?.[0]?.line) };
  let data: unknown;
  try {
    data = doc.toJS({ maxAliasCount: LIMITS.aliases });
  } catch {
    return { ok: false, result: fail('dashboard.yaml.error.aliases') };
  }
  return { ok: true, data, line: lineFinder(doc, lines) };
}

/** Ist das eine Datei von Glance? Seiten mit Spalten. */
export function isGlance(data: unknown): boolean {
  return isPlain(data) && Array.isArray(data.pages) && data.pages.some((p) => isPlain(p) && Array.isArray(p.columns));
}

/** Die Seiten einer Datei der WebSuite, noch ungeprüft. */
function websuitePages(data: Record<string, unknown>, notes: Message[], line: (p: Path) => number | undefined): RawPage[] | ImportResult {
  if (data.version !== undefined && data.version !== 1) return fail('dashboard.yaml.error.version', { version: String(data.version) }, line(['version']));
  if (!Array.isArray(data.pages)) return fail('dashboard.yaml.error.noPages', {}, line(['pages']));
  for (const key of Object.keys(data)) {
    if (key !== 'version' && key !== 'pages') notes.push({ key: 'dashboard.yaml.note.ignored', params: { key }, line: line([key]) });
  }
  const pages: RawPage[] = [];
  for (const [i, page] of data.pages.entries()) {
    if (!isPlain(page)) return fail('dashboard.yaml.error.page', { index: i + 1 }, line(['pages', i]));
    if (page.widgets !== undefined && !Array.isArray(page.widgets)) {
      return fail('dashboard.yaml.error.widgets', { index: i + 1 }, line(['pages', i, 'widgets']));
    }
    pages.push({
      name: page.name,
      path: ['pages', i],
      widgets: ((page.widgets as unknown[]) ?? []).map((w, j) => ({
        data: isPlain(w) ? w : {},
        path: ['pages', i, 'widgets', j]
      }))
    });
  }
  return pages;
}

// --- Glance ------------------------------------------------------------------

/**
 * Glance-Typ → Widget der WebSuite, in der Reihenfolge der Wahl: genommen wird das erste, das
 * es hier gibt (die Widgets liegen in Erweiterungen des Dashboards, `dashboard.links.bookmarks`).
 * Gibt es keins, steht das Widget mit dem ersten Typ als „nicht verfügbar“ im Bericht.
 */
export const GLANCE_TYPES: Record<string, string[]> = {
  bookmarks: ['dashboard.links.bookmarks', 'dashboard.bookmarks'],
  monitor: ['dashboard.web.monitor', 'dashboard.monitor'],
  calendar: ['dashboard.calendar.month', 'dashboard.calendar'],
  'calendar-legacy': ['dashboard.calendar.month', 'dashboard.calendar'],
  weather: ['dashboard.web.weather', 'dashboard.weather'],
  rss: ['dashboard.web.rss', 'dashboard.rss'],
  clock: ['dashboard.clock'],
  'server-stats': ['dashboard.system.server']
};

/** Widgets, die nur andere enthalten - ihre Kinder kommen flach auf die Seite. */
const GLANCE_CONTAINERS = new Set(['group', 'split-column']);

/** Welche Felder von Glance in welche der WebSuite gehen; der Rest steht im Bericht. */
function glanceConfig(type: string, w: Record<string, unknown>): { config: Record<string, unknown>; dropped: string[] } {
  const config: Record<string, unknown> = {};
  const used = new Set(['type', 'title']);
  const take = (from: string, to = from, map: (v: unknown) => unknown = (v) => v) => {
    if (w[from] === undefined) return;
    used.add(from);
    config[to] = map(w[from]);
  };
  const pick = (keys: string[]) => (v: unknown) =>
    Array.isArray(v) ? v.map((x) => (isPlain(x) ? Object.fromEntries(keys.filter((k) => x[k] !== undefined).map((k) => [k, x[k]])) : x)) : v;
  switch (type) {
    case 'bookmarks':
      take('groups', 'groups', (v) =>
        Array.isArray(v)
          ? v.map((g) => (isPlain(g) ? { ...(g.title !== undefined ? { title: g.title } : {}), links: pick(['title', 'url'])(g.links) } : g))
          : v
      );
      break;
    case 'monitor':
      take('sites', 'sites', pick(['title', 'url']));
      break;
    case 'weather':
      take('location');
      take('units');
      break;
    case 'rss':
      take('feeds', 'feeds', pick(['url', 'title']));
      take('limit');
      break;
    case 'clock':
      take('timezones', 'timezones', pick(['timezone', 'label']));
      break;
  }
  if (w['hide-header'] !== undefined) used.add('hide-header');
  return { config, dropped: Object.keys(w).filter((k) => !used.has(k)) };
}

/** Grösse aus der Spalte: schmal → klein oder hoch, breit → gross oder breit. */
function glanceSize(column: unknown, type: string): string {
  const small = column === 'small';
  const compact = type === 'clock' || type === 'weather' || type === 'server-stats';
  if (small) return compact ? 's' : 'tall';
  return compact ? 'm' : 'l';
}

function glancePages(
  data: Record<string, unknown>,
  notes: Message[],
  line: (p: Path) => number | undefined,
  available: Set<string>
): RawPage[] {
  for (const key of Object.keys(data)) {
    if (key !== 'pages') notes.push({ key: 'dashboard.yaml.note.glanceIgnored', params: { key }, line: line([key]) });
  }
  const pages: RawPage[] = [];
  (data.pages as unknown[]).forEach((page, i) => {
    if (!isPlain(page)) return;
    const widgets: RawWidget[] = [];
    const columns = Array.isArray(page.columns) ? page.columns : [];
    const walk = (list: unknown, path: Path, size: unknown) => {
      if (!Array.isArray(list)) return;
      list.forEach((w, j) => {
        const wpath = [...path, j];
        if (!isPlain(w) || typeof w.type !== 'string') {
          widgets.push({ data: {}, path: wpath });
          return;
        }
        if (GLANCE_CONTAINERS.has(w.type)) {
          walk(w.widgets, [...wpath, 'widgets'], size);
          return;
        }
        const candidates = Object.hasOwn(GLANCE_TYPES, w.type) ? GLANCE_TYPES[w.type] : undefined;
        const target = candidates?.find((c) => available.has(c)) ?? candidates?.[0];
        if (!target) {
          widgets.push({ data: { type: '' }, path: wpath, glance: w.type });
          return;
        }
        const { config, dropped } = glanceConfig(w.type, w);
        for (const key of dropped) {
          notes.push({ key: 'dashboard.yaml.note.glanceField', params: { field: key, type: w.type }, line: line([...wpath, key]) });
        }
        widgets.push({
          data: { type: target, size: glanceSize(size, w.type), ...(w.title !== undefined ? { title: w.title } : {}), ...config },
          path: wpath,
          glance: w.type
        });
      });
    };
    columns.forEach((col, c) => {
      if (isPlain(col)) walk(col.widgets, ['pages', i, 'columns', c, 'widgets'], col.size);
    });
    pages.push({ name: page.name ?? page.title, path: ['pages', i], widgets });
  });
  return pages;
}

// --- Zusammen ----------------------------------------------------------------

function parseSize(value: unknown): GridSize | null {
  if (typeof value !== 'string') return null;
  const v = value.trim().toLowerCase();
  if (Object.hasOwn(SIZE_ALIASES, v)) return SIZE_ALIASES[v];
  const m = /^(\d{1,2})\s*[x×]\s*(\d{1,2})$/.exec(v);
  return m ? { w: Number(m[1]), h: Number(m[2]) } : null;
}

/** Hat ein Text irgendwo einen Platzhalter `${…}`? Glance löst sie auf, wir nicht. */
function placeholders(value: unknown, path: string, out: string[]): void {
  if (typeof value === 'string' && value.includes('${')) out.push(path);
  else if (Array.isArray(value)) value.forEach((v, i) => placeholders(v, `${path}[${i + 1}]`, out));
  else if (isPlain(value)) for (const [k, v] of Object.entries(value)) placeholders(v, path ? `${path}.${k}` : k, out);
}

/**
 * Eine Datei lesen und prüfen - WebSuite oder Glance. Nichts wird gespeichert; zurück kommen die
 * Seiten für die Vorschau, die übersprungenen Widgets mit Grund und die Hinweise.
 */
export function parseDashboardYaml(text: string, ctx: ImportContext): ImportResult {
  const read = readYaml(text);
  if (!read.ok) return read.result;
  const { data, line } = read;
  if (!isPlain(data)) return fail('dashboard.yaml.error.notMap', {}, 1);
  const notes: Message[] = [];
  const glance = isGlance(data);
  const raw = glance ? glancePages(data, notes, line, new Set(ctx.widgets.map((w) => w.type))) : websuitePages(data, notes, line);
  if (!Array.isArray(raw)) return raw;
  if (raw.length > LIMITS.pages) return fail('dashboard.yaml.error.tooManyPages', { max: LIMITS.pages });

  const byType = new Map(ctx.widgets.map((w) => [w.type, w]));
  const modules = new Set(ctx.modules ?? ctx.widgets.map((w) => w.module.split('.')[0]));
  const pageName = ctx.pageName ?? defaultPageName;
  const keep = new Set(ctx.keepTypes ?? []);
  const skipped: Skipped[] = [];
  const boards: Board[] = [];

  raw.forEach((page, i) => {
    const name =
      typeof page.name === 'string' && page.name.trim() && !page.name.includes('${')
        ? page.name.trim().slice(0, LIMITS.name)
        : pageName(i);
    const placements: Placement[] = [];
    for (const item of page.widgets) {
      const at = line(item.path);
      const type = typeof item.data.type === 'string' ? item.data.type.trim() : '';
      const skip = (key: string, params: Record<string, string | number> = {}) =>
        skipped.push({ page: name, type: type || item.glance || '?', key, params, line: at });
      if (item.glance && !type) {
        skip('dashboard.yaml.reason.glanceUnknown', { type: item.glance });
        continue;
      }
      if (!type || !TYPE_PATTERN.test(type)) {
        skip('dashboard.yaml.reason.badType');
        continue;
      }
      if (placements.length >= LIMITS.widgets) {
        skip('dashboard.yaml.reason.pageFull', { max: LIMITS.widgets });
        continue;
      }
      const widget = byType.get(type);
      if (!widget && !keep.has(type)) {
        if (item.glance) skip('dashboard.yaml.reason.unavailable', { type });
        else if (!modules.has(type.split('.')[0])) skip('dashboard.yaml.reason.moduleMissing', { module: type.split('.')[0] });
        else skip('dashboard.yaml.reason.unavailable', { type });
        continue;
      }
      if (widget?.multiple === false && placements.some((p) => p.type === type)) {
        skip('dashboard.yaml.reason.duplicate');
        continue;
      }
      // Platzhalter von Glance (`${NAME}`, `${secret:…}`) lösen wir nicht auf.
      const found: string[] = [];
      placeholders(item.data, '', found);
      for (const field of found) notes.push({ key: 'dashboard.yaml.note.placeholder', params: { field, type }, line: at });

      const fieldNotes: Message[] = [];
      const rest = Object.fromEntries(Object.entries(item.data).filter(([k]) => k !== 'type' && k !== 'size'));
      const config = cleanConfig(widget, rest, fieldNotes);
      for (const n of fieldNotes) {
        if (n.params?.reason === 'dashboard.yaml.reason.placeholder') continue;
        notes.push({ ...n, params: { ...n.params, type }, line: at });
      }

      let size: GridSize = widget ? WIDGET_SIZES[widget.sizes[0] ?? 'm'] : WIDGET_SIZES.m;
      if (item.data.size !== undefined) {
        const parsed = parseSize(item.data.size);
        if (parsed) size = parsed;
        else notes.push({ key: 'dashboard.yaml.note.size', params: { size: String(item.data.size), type }, line: at });
      }
      placements.push({
        id: newId(),
        type,
        ...clampSize(size, widget),
        ...(Object.keys(config).length ? { config } : {})
      });
    }
    boards.push({ id: newId('b'), name, widgets: placements });
  });

  return { ok: true, report: { format: glance ? 'glance' : 'websuite', boards, skipped, notes } };
}

/** Die Vorschau: Seiten mit den Namen ihrer Widgets. */
export function preview(boards: Board[], widgets: Map<string, RegisteredWidget>, translate: (key: string) => string): PreviewPage[] {
  return boards.map((b) => ({
    name: b.name,
    widgets: b.widgets.map((p) => {
      const def = widgets.get(p.type);
      const own = typeof p.config?.title === 'string' ? p.config.title : '';
      return { type: p.type, title: own || (def ? translate(def.title) : p.type) };
    })
  }));
}

/** Übernehmen: alles ersetzen oder als neue Seiten anhängen - nie mehr Seiten als erlaubt. */
export function applyImport(state: DashboardState | null, boards: Board[], mode: 'replace' | 'append'): DashboardState {
  const all = (mode === 'append' && state ? [...state.boards, ...boards] : boards).slice(0, LIMITS.pages);
  const next = all.length ? all : [{ id: newId('b'), name: defaultPageName(0), widgets: [] }];
  const active = boards.find((b) => next.includes(b))?.id ?? state?.active ?? next[0].id;
  return { version: 1, active: next.some((b) => b.id === active) ? active : next[0].id, boards: next };
}

/**
 * Nach dem Bearbeiten als Text: was der Text nicht zeigt, vom alten Stand mitnehmen - die
 * Kennung jedes Widgets, seine Geheimnisse und, bei einem Widget ohne Definition (Modul aus), seine
 * Einstellungen. Zugeordnet wird je Seite (an derselben Stelle) nach Typ in Reihenfolge.
 */
export function carryOver(old: DashboardState, incoming: Board[], widgets: Map<string, RegisteredWidget>): DashboardState {
  const merged = incoming.map((board, i) => {
    const before = old.boards[i];
    if (!before) return board;
    const queue = new Map<string, Placement[]>();
    for (const p of before.widgets) queue.set(p.type, [...(queue.get(p.type) ?? []), p]);
    return {
      ...board,
      id: before.id,
      widgets: board.widgets.map((p) => {
        const prev = queue.get(p.type)?.shift();
        if (!prev) return p;
        // Was der Text nicht zeigt, bleibt: Geheimnisse, Inhalt ohne Schema, alles eines
        // Widgets ohne Definition.
        const shown = new Set(Object.keys(exportWidget(prev, widgets.get(p.type)).data));
        const kept: Record<string, unknown> = {};
        for (const [k, v] of Object.entries(prev.config ?? {})) if (!shown.has(k) && k !== 'title') kept[k] = v;
        const config = { ...kept, ...(p.config ?? {}) };
        return { ...p, id: prev.id, ...(Object.keys(config).length ? { config } : {}) };
      })
    };
  });
  if (merged.length === 0) return applyImport(null, [], 'replace');
  const boards = merged.slice(0, LIMITS.pages);
  return { version: 1, active: boards.some((b) => b.id === old.active) ? old.active : boards[0].id, boards };
}
