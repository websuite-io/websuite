import { emptyTheme, normalizeTheme, type DesignTheme } from '#core/design/designTokens.ts';
import type { Brightness } from '#core/platform/types.ts';
import { isLanguagePreference, type LanguagePreference } from '#core/i18n/translate.ts';

/**
 * Was auf dem Schirm steht, gegen das, was gesichert ist.
 *
 * Zwei Kopien derselben Felder und ein Vergleich - nicht ein Haufen
 * `changed`-Flags. Ein Flag kann lügen: es bleibt stehen, wenn man einen Wert
 * hin- und zurückstellt. Ein Vergleich nicht.
 *
 * Hier steht nur das Rechenbare: die Felder, die Abschnitte, der Vergleich und
 * die Übersetzung in die und aus der Form von `/api/settings`. Das Halten des
 * Zustands und die Nebenwirkungen - Design einhängen, Helligkeit anwenden -
 * stehen in `core/frontend/platform/settingsDraft.svelte.ts`. Dieselbe Teilung wie bei
 * `designTokens.ts` gegen `designTheme.svelte.ts`, und aus demselben Grund:
 * was ohne DOM und ohne Zustand auskommt, ist prüfbar.
 *
 * **Die Plattform kennt die Felder keines Moduls.** Bis zum Umbau nach dem White
 * Paper standen hier die Punktabzüge und die Spracherkennung von „Skript üben".
 * Jetzt meldet jedes Modul eine {@link ModuleSettingsSpec} an - Vorgaben,
 * Normalisierung, Abschnitte -, und alles hier rechnet mit dieser Beschreibung,
 * ohne zu wissen, was darin steht.
 */

// Dieselbe Doppelung wie bei `Mode`: der Begriff gehoert der Plattform.
export type { Brightness } from '#core/platform/types.ts';

/**
 * Die Felder der Plattform, die dem Speichern-Knopf gehören - und nur die.
 *
 * Mikrofon und Kamera stehen bewusst nicht hier (die wirken sofort und gelten
 * nur auf diesem Gerät), und Passwort auch nicht (eigenes Formular - ein
 * Passwortwechsel darf nicht in einem Sammelspeichern untergehen).
 *
 * **Nicht hier drin, und das ist die wahrscheinlichste Fehlerquelle:** `mode` -
 * hell oder dunkel, abgeleitet aus der Helligkeit - ist eine *Ansicht*, keine
 * Einstellung. Wer im Dunkelmodus eine helle Farbe einstellt, hat `brightness`
 * nicht geändert. Käme `mode` hier vor, würde ein Umschalten der Helligkeit als
 * ungespeicherte Änderung gemeldet werden.
 */
export interface PlatformSettings {
  brightness: Brightness;
  accent: string;
  theme: DesignTheme;
  /** Leer heisst: die Sprache des Browsers. */
  language: LanguagePreference;
}

export type PlatformField = keyof PlatformSettings;

/** Was ein Modul einstellt. Die Plattform kennt die Schlüssel nicht. */
export type ModuleValues = Record<string, unknown>;

/** Alles, was die Seite bearbeitet: die Plattform und je Modul eine eigene Zeile. */
export interface Settings {
  platform: PlatformSettings;
  modules: Record<string, ModuleValues>;
}

/**
 * Was ein Modul über seine Einstellungen sagt - genug, um sie zu laden, zu
 * vergleichen, zu verwerfen und zu speichern, ohne sie zu verstehen.
 */
export interface ModuleSettingsSpec {
  /** Die Modulkennung - dieselbe, die in `module.json` und als Django-Label steht. */
  module: string;
  /** Die Werte eines Kontos, das dieses Modul noch nie gespeichert hat. */
  defaults(): ModuleValues;
  /**
   * Was der Server liefert, in gültige Werte - jedes Feld mit Rückfall.
   * Unvollständiges kommt von mehreren Seiten: ein Modul, das noch nie gespeichert
   * hat, und Werte aus einer älteren Fassung.
   */
  fromApi(values: Record<string, unknown>): ModuleValues;
  /**
   * Abschnitte, damit „Änderungen verwerfen" etwas zum Verwerfen hat: ein
   * Abschnitt ist genau die Menge Felder, die ein Verwerfen-Knopf zurücknimmt.
   */
  sections: Record<string, readonly string[]>;
}

/**
 * Ein Feld, eindeutig über alle Besitzer: `platform.accent`, `scripts.success_reward`.
 *
 * Mit dem Besitzer davor, weil zwei Module dasselbe Feld kennen dürfen - ihre
 * Zeilen sind getrennt, also müssen es ihre Namen hier auch sein.
 */
export type FieldId = string;

/**
 * Ein Abschnitt: die drei der Plattform heissen wie bisher (`brightness`,
 * `accent`, `design`), die eines Moduls tragen dessen Kennung davor
 * (`scripts.grading`).
 */
export type SectionId = string;

export const PLATFORM_SECTIONS = {
  brightness: ['brightness'],
  accent: ['accent'],
  design: ['theme'],
  language: ['language']
} as const satisfies Record<string, readonly PlatformField[]>;

export type PlatformSectionId = keyof typeof PLATFORM_SECTIONS;

/** Die Reiter der Plattform und welche Abschnitte sie zeigen - für den Punkt an der Lasche. */
export const PLATFORM_TAB_SECTIONS = {
  darstellung: ['language', 'brightness', 'accent', 'design'],
  geraete: [],
  daten: [],
  konto: []
} as const satisfies Record<string, readonly PlatformSectionId[]>;

export type PlatformTabId = keyof typeof PLATFORM_TAB_SECTIONS;

export function moduleSection(module: string, section: string): SectionId {
  return `${module}.${section}`;
}

export function defaultPlatform(): PlatformSettings {
  return { brightness: 'system', accent: 'blau', theme: emptyTheme(), language: '' };
}

export function defaultSettings(specs: readonly ModuleSettingsSpec[] = []): Settings {
  const modules: Record<string, ModuleValues> = {};
  for (const spec of specs) modules[spec.module] = spec.defaults();
  return { platform: defaultPlatform(), modules };
}

const BRIGHTNESS_VALUES: readonly Brightness[] = ['system', 'light', 'dark'];

/** `value`, wenn es einer der erlaubten Werte ist, sonst `fallback`. */
export function oneOf<T extends string>(value: unknown, allowed: readonly T[], fallback: T): T {
  return allowed.includes(value as T) ? (value as T) : fallback;
}

/** Eine Zahl, auch aus einer Zeichenkette - sonst `fallback`, nie `NaN`. */
export function asNumber(value: unknown, fallback: number): number {
  const parsed = typeof value === 'number' ? value : Number.parseFloat(String(value));
  return Number.isFinite(parsed) ? parsed : fallback;
}

/** Die Form, in der `/api/settings` liest und schreibt. */
export interface SettingsPayload {
  platform?: Record<string, unknown> | null;
  modules?: Record<string, Record<string, unknown>> | null;
}

/**
 * Was der Server liefert, in das, womit die Seite arbeitet.
 *
 * Jedes Feld hat einen Rückfall, weil von mehreren Seiten Unvollständiges kommt:
 * ein Konto ohne Zeile, ein Modul, das noch nie gespeichert hat, und ein `theme`,
 * das Django als `{}` ausliefert. Die Werte eines Moduls ohne Beschreibung -
 * eines, das in diesem Produkt nicht aktiv ist - werden übergangen.
 */
export function fromApi(
  payload: SettingsPayload | null | undefined,
  specs: readonly ModuleSettingsSpec[] = []
): Settings {
  const fallback = defaultPlatform();
  const platform = payload?.platform ?? {};
  const modules: Record<string, ModuleValues> = {};
  for (const spec of specs) {
    modules[spec.module] = spec.fromApi(payload?.modules?.[spec.module] ?? {});
  }

  return {
    platform: {
      brightness: oneOf(platform.brightness, BRIGHTNESS_VALUES, fallback.brightness),
      accent:
        typeof platform.accent === 'string' && platform.accent
          ? platform.accent
          : fallback.accent,
      theme: normalizeTheme(platform.theme),
      language: isLanguagePreference(platform.language) ? platform.language : fallback.language
    },
    modules
  };
}

/**
 * Alles, was gesichert wird, in einem Rutsch - aber nach Besitzer getrennt.
 *
 * Immer alle Felder und nicht nur die geänderten: ein Schreibvorgang mit genau
 * diesem Rumpf ist unabhängig davon richtig, was zwischendurch jemand anders
 * geschrieben hat.
 *
 * Nur die **angemeldeten** Module stehen unter `modules` — wer nur seine eigenen
 * mitsendet, lässt die anderen unberührt. Genau dafür hat jedes Modul eine
 * eigene Zeile und keinen Schlüssel in einem gemeinsamen JSON.
 */
export function toApi(
  settings: Settings,
  specs: readonly ModuleSettingsSpec[] = []
): SettingsPayload {
  const platform: Record<string, unknown> = {};
  for (const field of Object.keys(defaultPlatform()) as PlatformField[]) {
    platform[field] = toPlain(settings.platform[field]);
  }

  const modules: Record<string, Record<string, unknown>> = {};
  for (const spec of specs) {
    modules[spec.module] = toPlain(settings.modules[spec.module] ?? spec.defaults());
  }

  return { platform, modules };
}

/** Aus einem `$state`-Proxy ein gewöhnliches Objekt - zum Senden und Vergleichen. */
function toPlain<T>(value: T): T {
  if (value === null || typeof value !== 'object') return value;
  if (Array.isArray(value)) return value.map(toPlain) as unknown as T;
  const out: Record<string, unknown> = {};
  for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
    out[key] = toPlain(item);
  }
  return out as T;
}

/**
 * Gleich oder nicht - nach *sortierten* Schlüsseln.
 *
 * `JSON.stringify` würde hier reichen, wenn die Schlüsselreihenfolge verlässlich
 * wäre. Bei `theme` ist sie es nicht: `setColor` und `clearColor` in
 * `designTokens.ts` fügen Schlüssel in beliebiger Reihenfolge ein und löschen
 * sie wieder. Zwei inhaltlich gleiche Designs wären dann verschieden - und der
 * Speichern-Knopf stünde auf „geändert", obwohl nichts geändert ist.
 */
export function equal(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== typeof b) return false;
  if (a === null || b === null || typeof a !== 'object') return false;

  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    return a.every((item, index) => equal(item, b[index]));
  }

  const left = a as Record<string, unknown>;
  const right = b as Record<string, unknown>;
  const leftKeys = Object.keys(left).sort();
  const rightKeys = Object.keys(right).sort();

  if (leftKeys.length !== rightKeys.length) return false;
  if (leftKeys.some((key, index) => key !== rightKeys[index])) return false;
  return leftKeys.every((key) => equal(left[key], right[key]));
}

/** Jeder Abschnitt mit seinen Feldern - die der Plattform und die aller Module. */
export function allSections(
  specs: readonly ModuleSettingsSpec[] = []
): Record<SectionId, readonly FieldId[]> {
  const out: Record<SectionId, readonly FieldId[]> = {};
  for (const [section, fields] of Object.entries(PLATFORM_SECTIONS)) {
    out[section] = fields.map((field) => `platform.${field}`);
  }
  for (const spec of specs) {
    for (const [section, fields] of Object.entries(spec.sections)) {
      out[moduleSection(spec.module, section)] = fields.map((field) => `${spec.module}.${field}`);
    }
  }
  return out;
}

/** Den Wert eines Feldes lesen. */
export function read(settings: Settings, field: FieldId): unknown {
  const dot = field.indexOf('.');
  const owner = field.slice(0, dot);
  const key = field.slice(dot + 1);
  if (owner === 'platform') return settings.platform[key as PlatformField];
  return settings.modules[owner]?.[key];
}

function write(settings: Settings, field: FieldId, value: unknown): void {
  const dot = field.indexOf('.');
  const owner = field.slice(0, dot);
  const key = field.slice(dot + 1);
  if (owner === 'platform') {
    (settings.platform as unknown as Record<string, unknown>)[key] = value;
  } else {
    settings.modules[owner] = { ...(settings.modules[owner] ?? {}), [key]: value };
  }
}

/** Alle Felder eines Abschnitts, oder alle überhaupt, wenn keiner genannt ist. */
export function fieldsOf(
  specs: readonly ModuleSettingsSpec[],
  section?: SectionId
): readonly FieldId[] {
  const sections = allSections(specs);
  if (section) return sections[section] ?? [];
  return Object.values(sections).flat();
}

/** Welche Felder vom gesicherten Stand abweichen. */
export function dirtyFields(
  saved: Settings,
  draft: Settings,
  specs: readonly ModuleSettingsSpec[] = []
): Set<FieldId> {
  const out = new Set<FieldId>();
  for (const field of fieldsOf(specs)) {
    if (!equal(read(saved, field), read(draft, field))) out.add(field);
  }
  return out;
}

export function isDirty(
  saved: Settings,
  draft: Settings,
  specs: readonly ModuleSettingsSpec[] = [],
  section?: SectionId
): boolean {
  return fieldsOf(specs, section).some((field) => !equal(read(saved, field), read(draft, field)));
}

/** Die Abschnitte, in denen etwas offen ist - für den Zähler am Knopf. */
export function dirtySections(
  saved: Settings,
  draft: Settings,
  specs: readonly ModuleSettingsSpec[] = []
): SectionId[] {
  return Object.keys(allSections(specs)).filter((section) =>
    isDirty(saved, draft, specs, section)
  );
}

/**
 * Den Entwurf eines Abschnitts auf den gesicherten Stand zurückholen.
 *
 * Gibt eine neue Kopie zurück statt zu verändern, damit das Rechnen hier
 * nebenwirkungsfrei bleibt; das Zuweisen und das Anwenden macht der Store.
 */
export function withDiscarded(
  saved: Settings,
  draft: Settings,
  specs: readonly ModuleSettingsSpec[] = [],
  section?: SectionId
): Settings {
  const next = clone(draft);
  for (const field of fieldsOf(specs, section)) {
    // Ein strukturelles Feld muss kopiert werden, sonst teilen Entwurf und
    // gesicherter Stand dasselbe Objekt - und die nächste Änderung am Entwurf
    // würde den Vergleich blind machen.
    write(next, field, clone(read(saved, field)));
  }
  return next;
}

export function clone<T>(value: T): T {
  return toPlain(value);
}
