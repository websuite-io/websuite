import { Document, parseDocument } from 'yaml';
import { LOCALES, isLocale, samePlaceholders, type Catalog, type Locale, type TermOverrides } from '#core/i18n/translate.ts';

/**
 * Einstellungen → Begriffe (Core 1.3.4) - das Rechnen, ohne Svelte und darum prüfbar: die Liste aller
 * Texte, die Suche, „Ersetzen in allen Texten“ und das Anpassungspaket (YAML).
 */

export const LOCALE_IDS = LOCALES.map((locale) => locale.id) as Locale[];

/** Ein Schlüssel mit seinen Texten: Original aus dem Katalog, eigener Text, wenn es einen gibt. */
export interface TermEntry {
  key: string;
  /** Modul oder Erweiterung, der der Schlüssel gehört - leer für den Core. */
  owner: string;
  original: Record<Locale, string>;
  own: Partial<Record<Locale, string>>;
}

/** Häufige Begriffe - oben als Vorschlag, wenn sie in den Texten vorkommen. */
export const SUGGESTED: Record<Locale, string[]> = {
  de: ['Anliegen', 'Leistungen', 'Organisationen', 'Leads', 'Kunden', 'Projekte', 'Tickets'],
  en: ['Requests', 'Services', 'Organizations', 'Leads', 'Customers', 'Projects', 'Tickets']
};

/**
 * Alle Schlüssel des Katalogs als Liste - nur die des Core und der Module, die `visible` lässt
 * (eingeschaltet). Eigene Texte zu Schlüsseln, die es nicht (mehr) gibt, zeigt die Liste nicht.
 */
export function buildEntries(
  catalog: Catalog,
  owners: ReadonlyMap<string, string>,
  overrides: TermOverrides,
  visible: (owner: string) => boolean = () => true
): TermEntry[] {
  const entries: TermEntry[] = [];
  for (const key of Object.keys(catalog.de).sort()) {
    // Suchwörter der Einstellungen (`settings.tab.….keywords`) zeigt die Oberfläche nie.
    if (key.endsWith('.keywords')) continue;
    const owner = owners.get(key) ?? '';
    if (owner && !visible(owner)) continue;
    const original = {} as Record<Locale, string>;
    const own: Partial<Record<Locale, string>> = {};
    for (const locale of LOCALE_IDS) {
      original[locale] = catalog[locale]?.[key] ?? catalog.de[key];
      const text = overrides[locale]?.[key];
      if (text) own[locale] = text;
    }
    entries.push({ key, owner, original, own });
  }
  return entries;
}

/** Der Text, der gilt: der eigene, sonst das Original. */
export const effective = (entry: TermEntry, locale: Locale): string => entry.own[locale] ?? entry.original[locale];

/** Suche über Schlüssel, Originale und eigene Texte beider Sprachen, ohne Groß-/Kleinschreibung. */
export function searchEntries(entries: TermEntry[], query: string, onlyOwn = false): TermEntry[] {
  const needle = query.trim().toLowerCase();
  return entries.filter((entry) => {
    if (onlyOwn && !Object.keys(entry.own).length) return false;
    if (!needle) return true;
    const haystack = [entry.key, ...Object.values(entry.original), ...Object.values(entry.own)].join('\n').toLowerCase();
    return haystack.includes(needle);
  });
}

/** Ein eigener Text passt, wenn er nicht leer ist und dieselben Platzhalter hat wie das Original. */
export function checkOwn(original: string, own: string): 'ok' | 'empty' | 'placeholders' {
  if (!own.trim()) return 'empty';
  return samePlaceholders(original, own) ? 'ok' : 'placeholders';
}

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const flip = (word: string) => {
  const first = word.charAt(0);
  const other = first === first.toUpperCase() ? first.toLowerCase() : first.toUpperCase();
  return other + word.slice(1);
};
const upperFirst = (word: string) => word.charAt(0) === word.charAt(0).toUpperCase() && word.charAt(0) !== word.charAt(0).toLowerCase();

/** Das Wort als ganzes Wort, groß oder klein am Anfang („Anliegen“, „anliegen“) - nicht in „Anliegens“. */
function wordPattern(word: string): RegExp {
  const forms = [...new Set([word, flip(word)])].map(escape).join('|');
  return new RegExp(`(?<![\\p{L}\\p{N}_])(?:${forms})(?![\\p{L}\\p{N}_])`, 'gu');
}

/**
 * `from` durch `to` ersetzen - nur ganze Wörter, nie in Platzhaltern (`{name}`). Steht das Wort klein
 * da („die anliegen“), kommt auch der Ersatz klein. `null`, wenn es nicht vorkommt.
 */
export function replaceWord(text: string, from: string, to: string): string | null {
  const word = from.trim();
  if (!word) return null;
  const pattern = wordPattern(word);
  let changed = false;
  const parts = text.split(/(\{\w+\})/);
  const next = parts.map((part, index) => {
    if (index % 2 === 1) return part;
    return part.replace(pattern, (match) => {
      changed = true;
      if (!to) return to;
      // Wie das gefundene Wort: groß oder klein am Anfang.
      return upperFirst(match) === upperFirst(to) ? to : flip(to);
    });
  });
  return changed ? next.join('') : null;
}

/** Wie oft kommt das Wort in den Texten vor (ganze Wörter) - für die Vorschläge oben. */
export function countWord(entries: TermEntry[], locale: Locale, word: string): number {
  const pattern = wordPattern(word);
  let count = 0;
  for (const entry of entries) {
    const text = effective(entry, locale).replace(/\{\w+\}/g, '');
    count += text.match(pattern)?.length ?? 0;
  }
  return count;
}

export interface ReplacePlan {
  key: string;
  before: string;
  after: string;
}

/** Was „Ersetzen in allen Texten“ ändern würde - je Schlüssel vorher und nachher, zum Abhaken. */
export function planReplace(entries: TermEntry[], locale: Locale, from: string, to: string): ReplacePlan[] {
  const plan: ReplacePlan[] = [];
  for (const entry of entries) {
    const before = effective(entry, locale);
    const after = replaceWord(before, from, to);
    if (after !== null && after !== before) plan.push({ key: entry.key, before, after });
  }
  return plan;
}

/**
 * Die Änderungen für den Server: zurück auf `null`, wo der neue Text das Original ist (dann gilt
 * wieder der Katalog), sonst der neue Text.
 */
export function changesFor(entries: TermEntry[], locale: Locale, plan: ReplacePlan[]): Record<string, string | null> {
  const byKey = new Map(entries.map((entry) => [entry.key, entry]));
  const changes: Record<string, string | null> = {};
  for (const step of plan) {
    const entry = byKey.get(step.key);
    changes[step.key] = entry && entry.original[locale] === step.after ? null : step.after;
  }
  return changes;
}

// --- Anpassungspaket (YAML) ----------------------------------------------------------------------

/*
 *     version: 1
 *     terms:
 *       tickets.list.title:
 *         de: Anliegen
 *         en: Requests
 *
 * Dieselbe Bibliothek und dieselben Grenzen wie die Zusatzfelder (`yaml`, 256 KB, keine Tags, wenige
 * Aliase). Geprüft wird am Server (`terms_api.clean_changes`: Schlüssel, Länge, kein HTML); hier nur
 * gelesen und grob vorsortiert.
 */

export const YAML_MAX_BYTES = 256 * 1024;
const MAX_ALIASES = 20;
const KEY = /^[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}$/;

export type TermsYamlResult =
  | { ok: true; overrides: TermOverrides; count: number }
  | { ok: false; key: string; params?: Record<string, string | number> };

export function toTermsYaml(overrides: TermOverrides): string {
  const terms: Record<string, Partial<Record<Locale, string>>> = {};
  for (const locale of LOCALE_IDS) {
    for (const [key, text] of Object.entries(overrides[locale] ?? {})) {
      (terms[key] ??= {})[locale] = text;
    }
  }
  const sorted = Object.fromEntries(Object.entries(terms).sort(([a], [b]) => a.localeCompare(b)));
  return new Document({ version: 1, terms: sorted }).toString({ lineWidth: 0 });
}

const isPlain = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === 'object' && !Array.isArray(v) && Object.getPrototypeOf(v) === Object.prototype;

export function parseTermsYaml(text: string): TermsYamlResult {
  if (new TextEncoder().encode(text).length > YAML_MAX_BYTES) {
    return { ok: false, key: 'terms.yaml.tooLarge', params: { max: YAML_MAX_BYTES / 1024 } };
  }
  const doc = parseDocument(text, { prettyErrors: true, uniqueKeys: true, schema: 'core', merge: false });
  const error = doc.errors[0];
  if (error) return { ok: false, key: 'terms.yaml.syntax', params: { line: error.linePos?.[0]?.line ?? 1 } };
  if (doc.warnings.length) return { ok: false, key: 'terms.yaml.tag' };
  let data: unknown;
  try {
    data = doc.toJS({ maxAliasCount: MAX_ALIASES });
  } catch {
    return { ok: false, key: 'terms.yaml.aliases' };
  }
  if (!isPlain(data) || !isPlain(data.terms)) return { ok: false, key: 'terms.yaml.noTerms' };
  if (data.version !== undefined && data.version !== 1) {
    return { ok: false, key: 'terms.yaml.version', params: { version: String(data.version) } };
  }
  const overrides: TermOverrides = {};
  let count = 0;
  for (const [key, texts] of Object.entries(data.terms)) {
    if (!KEY.test(key) || !isPlain(texts)) return { ok: false, key: 'terms.yaml.badEntry', params: { key: key.slice(0, 80) } };
    for (const [locale, own] of Object.entries(texts)) {
      if (!isLocale(locale) || typeof own !== 'string') {
        return { ok: false, key: 'terms.yaml.badEntry', params: { key: key.slice(0, 80) } };
      }
      (overrides[locale] ??= {})[key] = own;
      count += 1;
    }
  }
  return { ok: true, overrides, count };
}
