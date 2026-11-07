/**
 * Übersetzen ohne Bibliothek - das Rechnen, ohne Zustand und darum prüfbar.
 *
 * Vorbild ist der Einrichtungs-Assistent von WebSuite (`setup/i18n.ts` im Fork):
 * flache Schlüssel mit Punkten, `{name}` als Platzhalter, Rückfall auf Deutsch
 * und zuletzt auf den Schlüssel selbst. Ein fehlender Text zeigt sich so als
 * `settings.tabs.info` auf dem Schirm, statt still leer zu bleiben.
 *
 * Den Zustand (welche Sprache gerade gilt) hält `i18n.svelte.ts`.
 */

export const LOCALES = [
  { id: 'de', label: 'Deutsch' },
  { id: 'en', label: 'English' }
] as const;

export type Locale = (typeof LOCALES)[number]['id'];

/** Was am Konto steht: eine Sprache, oder leer für „die des Browsers". */
export type LanguagePreference = Locale | '';

export const DEFAULT_LOCALE: Locale = 'de';

/** Texte einer Sprache: Schlüssel → Text. */
export type Messages = Record<string, string>;

/** Alle Texte, je Sprache. Deutsch ist vollständig, die anderen dürfen Lücken haben. */
export type Catalog = Record<Locale, Messages>;

export function isLocale(value: unknown): value is Locale {
  return LOCALES.some((locale) => locale.id === value);
}

export function isLanguagePreference(value: unknown): value is LanguagePreference {
  return value === '' || isLocale(value);
}

/** `{name}` durch `vars.name` ersetzen; Unbekanntes bleibt stehen. */
export function fill(text: string, vars?: Record<string, string | number>): string {
  if (!vars) return text;
  return text.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in vars ? String(vars[name]) : match
  );
}

/**
 * Eigene Texte dieser Instanz (Einstellungen → Begriffe, `/api/i18n/overrides`) - je Sprache
 * Schlüssel → Text. Sie gehen dem Katalog vor; geprüft mit `validOverrides`.
 */
export type TermOverrides = Partial<Record<Locale, Messages>>;

export function translate(
  catalog: Catalog,
  locale: Locale,
  key: string,
  vars?: Record<string, string | number>,
  overrides?: TermOverrides
): string {
  const text =
    overrides?.[locale]?.[key] ??
    catalog[locale]?.[key] ??
    overrides?.[DEFAULT_LOCALE]?.[key] ??
    catalog[DEFAULT_LOCALE]?.[key] ??
    key;
  return fill(text, vars);
}

/** Platzhalter, die `t()` von selbst einsetzt - ein eigener Text darf sie nennen oder weglassen. */
export const AUTO_PLACEHOLDERS = ['brand', 'oidc'] as const;

/** Die Platzhalter eines Textes (`{name}`), sortiert und ohne Doppelte - ohne die von `t()` selbst. */
export function placeholders(text: string): string[] {
  const found = new Set<string>();
  for (const match of text.matchAll(/\{(\w+)\}/g)) {
    if (!(AUTO_PLACEHOLDERS as readonly string[]).includes(match[1])) found.add(match[1]);
  }
  return [...found].sort();
}

/** Hat der eigene Text dieselben Platzhalter wie der Text im Katalog? */
export function samePlaceholders(original: string, own: string): boolean {
  const a = placeholders(original);
  const b = placeholders(own);
  return a.length === b.length && a.every((name, index) => name === b[index]);
}

/** Der Text des Katalogs zu `key` in `locale`, ohne eigene Texte - mit Rückfall auf Deutsch. */
export function catalogText(catalog: Catalog, locale: Locale, key: string): string | undefined {
  return catalog[locale]?.[key] ?? catalog[DEFAULT_LOCALE]?.[key];
}

/**
 * Die eigenen Texte, die gelten dürfen: nur zu Schlüsseln, die es im Katalog gibt, nicht leer, und mit
 * denselben Platzhaltern wie der Text, den sie ersetzen. Was nicht passt (ein Modul ist aus, ein
 * Update hat einen Platzhalter dazugenommen), fällt still weg - dann steht der Text des Katalogs da.
 */
export function validOverrides(catalog: Catalog, overrides: TermOverrides): TermOverrides {
  const result: TermOverrides = {};
  for (const [locale, texts] of Object.entries(overrides) as [Locale, Messages][]) {
    if (!isLocale(locale) || !texts || typeof texts !== 'object') continue;
    const kept: Messages = {};
    for (const [key, own] of Object.entries(texts)) {
      const original = catalogText(catalog, locale, key);
      if (typeof own !== 'string' || !own.trim() || original === undefined) continue;
      if (samePlaceholders(original, own)) kept[key] = own;
    }
    result[locale] = kept;
  }
  return result;
}

/**
 * Welche Sprache gilt: die gewählte, sonst die des Browsers.
 *
 * Deutsch nur, wenn der Browser Deutsch spricht - sonst Englisch, weil das
 * mehr Menschen lesen können als Deutsch. Wie `defaultLang()` im Fork.
 */
export function resolveLocale(
  preference: unknown,
  browserLanguages: readonly string[] = []
): Locale {
  if (isLocale(preference)) return preference;
  for (const language of browserLanguages) {
    const base = language.toLowerCase().split('-')[0];
    if (isLocale(base)) return base;
  }
  return browserLanguages.length ? 'en' : DEFAULT_LOCALE;
}

/** Texte eines Moduls dazunehmen - nur unter seiner Kennung (`crm.…`). */
export function withMessages(
  catalog: Catalog,
  owner: string,
  messages: Partial<Record<Locale, Messages>>
): Catalog {
  const next: Catalog = { ...catalog };
  for (const [locale, texts] of Object.entries(messages) as [Locale, Messages][]) {
    if (!isLocale(locale) || !texts) continue;
    for (const key of Object.keys(texts)) {
      if (!key.startsWith(owner + '.')) {
        throw new Error(`"${owner}" kann den Text "${key}" nicht anmelden - nur "${owner}.…".`);
      }
    }
    next[locale] = { ...next[locale], ...texts };
  }
  return next;
}

/**
 * Texte ersetzen - nur für Erweiterungen des Produkts (`products/<p>/extensions/`, geprüft in der
 * Registry): „Mit Libre Workspace anmelden“ statt des allgemeinen Textes des Core. Der Schlüssel
 * muss es schon geben (auf Deutsch, der Vorgabe) - ein Tippfehler fiele sonst still durch.
 */
export function withOverrides(
  catalog: Catalog,
  owner: string,
  overrides: Partial<Record<Locale, Messages>>
): Catalog {
  const next: Catalog = { ...catalog };
  for (const [locale, texts] of Object.entries(overrides) as [Locale, Messages][]) {
    if (!isLocale(locale) || !texts) continue;
    for (const key of Object.keys(texts)) {
      if (!(key in catalog[DEFAULT_LOCALE])) {
        throw new Error(`"${owner}" kann den Text "${key}" nicht ersetzen - den gibt es nicht.`);
      }
    }
    next[locale] = { ...next[locale], ...texts };
  }
  return next;
}

/**
 * Ein Text aus einem Manifest in einer Sprache: auf Englisch `<feld>_en`, wenn es da ist, sonst der
 * deutsche `<feld>`. Rein, damit es ohne Svelte testbar ist - `inLanguage()` in `i18n.svelte.ts`
 * reicht die geltende Sprache herein.
 */
export function pickLanguage(item: object | null | undefined, field: string, locale: string): string {
  if (!item) return '';
  const values = item as Record<string, unknown>;
  const english = locale === 'en' ? values[`${field}_en`] : undefined;
  const text = typeof english === 'string' && english ? english : values[field];
  return typeof text === 'string' ? text : '';
}
