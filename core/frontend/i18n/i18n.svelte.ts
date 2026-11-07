import { browser } from '$app/env';
import { de } from './de';
import { en } from './en';
import { BRAND } from '#core/design/brand/brand.ts';
import {
  isLanguagePreference,
  resolveLocale,
  pickLanguage,
  translate,
  validOverrides,
  withMessages,
  withOverrides,
  type Catalog,
  type LanguagePreference,
  type Locale,
  type Messages,
  type TermOverrides
} from './translate';

export * from './translate';

/**
 * Die Sprache der Oberfläche - und `t()`, das sie liest.
 *
 * `t()` liest `current`, einen `$state`: jede Vorlage, die `t()` aufruft, wird
 * neu gezeichnet, sobald die Sprache wechselt. Kein Neuladen, kein Store zum
 * Abonnieren.
 *
 * Dieselbe Teilung wie bei Helligkeit und Akzent (`design/theme.ts`,
 * `design/accent.ts`): `language.set()` wendet an, `language.persist()` schreibt
 * die Kopie im Browser, die `app.html` vor dem ersten Zeichnen liest, und die
 * Wahrheit in `user_settings.language` schreibt der Aufrufer.
 */

const STORAGE_KEY = 'language';

/** Alle Texte: die des Core, dazu die, die Module mit `messages` anmelden. */
let catalog: Catalog = { de, en };
/** Wem ein Schlüssel gehört (Modul oder Erweiterung) - fehlt er, dem Core. Für Einstellungen → Begriffe. */
const owners = new Map<string, string>();

/**
 * Eigene Texte dieser Instanz (Einstellungen → Begriffe, Core 1.3.4): wie der Server sie meldet
 * (`raw`) und die, die gelten dürfen (`validOverrides`: Schlüssel bekannt, gleiche Platzhalter).
 * Ein `$state`, damit jede Vorlage neu zeichnet, sobald sie geladen sind.
 */
let rawOverrides: TermOverrides = {};
let termOverrides = $state.raw<TermOverrides>({});

function browserLanguages(): readonly string[] {
  return browser ? navigator.languages ?? [navigator.language] : [];
}

function stored(): LanguagePreference {
  if (!browser) return '';
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return isLanguagePreference(value) ? value : '';
  } catch {
    return '';
  }
}

let preference = $state<LanguagePreference>(stored());
let current = $state<Locale>(resolveLocale(stored(), browserLanguages()));

function paint(locale: Locale) {
  if (browser) document.documentElement.lang = locale;
}

/**
 * Den Text zu `key` in der Sprache, die gerade gilt.
 *
 * `{brand}` steht in jedem Text zur Verfügung - der Name aus dem Produkt
 * (`core/design/brand/brand.ts`), damit kein Text „modulstack.app“ oder „WebSuite“ fest nennt.
 */
export function t(key: string, vars?: Record<string, string | number>): string {
  // `{oidc}`: der Anmeldedienst des Produkts (`oidc.name`, etwa „Libre Workspace“), sonst allgemein.
  const oidc = BRAND.oidc || translate(catalog, current, 'auth.oidc.default', undefined, termOverrides);
  return translate(catalog, current, key, { brand: BRAND.name, oidc, ...vars }, termOverrides);
}

/** Die eigenen Texte setzen - beim Start aus `/api/i18n/overrides`, nach dem Speichern neu. */
export function setTermOverrides(overrides: TermOverrides): void {
  rawOverrides = overrides;
  termOverrides = validOverrides(catalog, overrides);
}

/** Der Katalog ohne eigene Texte, dazu wem welcher Schlüssel gehört - nur für Einstellungen → Begriffe. */
export function catalogSnapshot(): { catalog: Catalog; owners: ReadonlyMap<string, string> } {
  return { catalog, owners };
}

/** Die Texte eines Moduls - aufgerufen von der Registry beim Anmelden. */
/**
 * Ein Text aus einem Manifest (`module.json`, `extension.json`, Store-Katalog) in der Sprache, die
 * gilt: auf Englisch `<feld>_en`, wenn das Manifest es nennt, sonst der deutsche `<feld>` (Core 1.3.2).
 * `inLanguage(ext, 'summary')` statt `ext.summary`.
 */
export function inLanguage(item: object | null | undefined, field: string): string {
  return pickLanguage(item, field, current);
}

export function addMessages(owner: string, messages: Partial<Record<Locale, Messages>>): void {
  catalog = withMessages(catalog, owner, messages);
  for (const texts of Object.values(messages)) for (const key of Object.keys(texts ?? {})) owners.set(key, owner);
  if (Object.keys(rawOverrides).length) termOverrides = validOverrides(catalog, rawOverrides);
}

/** Texte ersetzen - nur Erweiterungen des Produkts, geprüft in der Registry (`withModule`). */
export function addOverrides(owner: string, overrides: Partial<Record<Locale, Messages>>): void {
  catalog = withOverrides(catalog, owner, overrides);
  if (Object.keys(rawOverrides).length) termOverrides = validOverrides(catalog, rawOverrides);
}

export const language = {
  /** Die Sprache, die gerade gilt - für `Intl` und `lang`. */
  get locale(): Locale {
    return current;
  },

  /** Was gewählt ist; leer heisst „die des Browsers". */
  get preference(): LanguagePreference {
    return preference;
  },

  /** Anwenden: sofort auf dem Schirm, sonst nichts. */
  set(value: LanguagePreference) {
    preference = value;
    current = resolveLocale(value, browserLanguages());
    paint(current);
  },

  /** Festschreiben im Browser - die Kopie, die `app.html` vor dem Zeichnen liest. */
  persist(value: LanguagePreference) {
    if (!browser) return;
    try {
      if (value) localStorage.setItem(STORAGE_KEY, value);
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* Privates Fenster: dann gilt es eben nur für diese Sitzung. */
    }
  },

  /** Falls das Inline-Skript in `app.html` nicht gelaufen ist. */
  initialize() {
    this.set(stored());
  }
};
