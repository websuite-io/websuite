import type { Component } from 'svelte';
import type { IconName } from './registry';
import { appPath } from '#core/design/safeHref.ts';

/**
 * Der Vertrag für Widgets - was ein Modul anmeldet, damit ein Dashboard es zeigen kann.
 *
 * Er steht im **Core** und nicht im Dashboard-Modul, aus demselben Grund wie die
 * Einstellungen eines Moduls (`platform/moduleSettings.ts`): Skript und CRM
 * melden Widgets an, ohne vom Dashboard abzuhängen, und das Dashboard zeigt
 * sie, ohne Skript oder CRM zu kennen. Gemeldet wird am Registry-Eintrag
 * (`widgets` in `registry.ts`), gelesen über `modules.widgets`.
 *
 * Getrennt sind vier Dinge:
 *
 * - **Definition** (hier): Typ, Name, Grössen, Einstellungsfelder, Berechtigung
 * - **Darstellung**: die Komponente, die `load()` liefert - erst geladen, wenn
 *   das Widget auf einer Seite steht
 * - **Daten**: holt die Komponente selbst, über die API ihres Moduls
 * - **Anordnung**: gehört dem Dashboard (wo, wie gross, welche Einstellungen)
 */

/** Die Familien aus dem Katalog - für Gruppierung und Suche beim Hinzufügen. */
export const WIDGET_CATEGORIES = {
  apps: 'Apps und Links',
  kpi: 'Kennzahlen',
  monitoring: 'Überwachung',
  chart: 'Diagramme',
  info: 'Informationen',
  action: 'Aktionen'
} as const;

export type WidgetCategory = keyof typeof WIDGET_CATEGORIES;

/**
 * Dieselben Familien als Schlüssel für `t()` - der Name in der Sprache, die
 * gerade gilt. `WIDGET_CATEGORIES` bleibt für Aufrufer, die noch den deutschen
 * Namen lesen.
 */
export const WIDGET_CATEGORY_KEYS: Record<WidgetCategory, string> = {
  apps: 'shell.widgets.category.apps',
  kpi: 'shell.widgets.category.kpi',
  monitoring: 'shell.widgets.category.monitoring',
  chart: 'shell.widgets.category.chart',
  info: 'shell.widgets.category.info',
  action: 'shell.widgets.category.action'
};

/**
 * Die drei Grössen im Raster aus zwölf Spalten. Ein Widget nennt, welche ihm
 * passen; frei zwischen den Stufen ziehen lässt sich trotzdem (Breite und Höhe
 * in Rasterzellen), aber nur innerhalb von `minSize` und `maxSize`.
 */
export const WIDGET_SIZES = {
  s: { w: 3, h: 2 },
  m: { w: 6, h: 3 },
  l: { w: 12, h: 4 }
} as const;

export type WidgetSizeName = keyof typeof WIDGET_SIZES;

export interface GridSize {
  w: number;
  h: number;
}

export const GRID_COLUMNS = 12;
export const MAX_ROWS = 8;

/** Ein Feld im Einstellungsdialog eines Widgets. */
export type WidgetConfigField =
  | { key: string; label: string; type: 'text'; placeholder?: string }
  | { key: string; label: string; type: 'number'; min?: number; max?: number }
  | { key: string; label: string; type: 'boolean' }
  | {
      key: string;
      label: string;
      type: 'select';
      /** Fest oder zur Laufzeit - etwa die Apps, die gerade eingeschaltet sind. */
      options: WidgetOption[] | (() => WidgetOption[]);
    };

/**
 * Ein Feld in den Einstellungen eines Widgets, wie es in einer Datei stehen darf (Dashboard als
 * YAML, Dashboard 0.3). Was ein Import nicht in `configSchema` findet, übernimmt er nicht.
 * `secret: true` geht nie in einen Export - etwa ein Schlüssel oder Passwort.
 */
export type WidgetSchemaField = (
  | { type: 'string'; max?: number; options?: string[] }
  /** Eine Adresse - geprüft mit `safeHref` (http, https, mailto, tel oder ein Pfad der App). */
  | { type: 'url' }
  | { type: 'number'; min?: number; max?: number }
  | { type: 'boolean' }
  | { type: 'list'; of: WidgetSchemaField; max?: number }
  | { type: 'object'; fields: Record<string, WidgetSchemaField> }
) & { secret?: boolean };

export interface WidgetOption {
  value: string;
  label: string;
}

/** Die Auswahl eines Felds, ob fest oder zur Laufzeit gebildet. */
export function optionsOf(field: { options: WidgetOption[] | (() => WidgetOption[]) }): WidgetOption[] {
  return typeof field.options === 'function' ? field.options() : field.options;
}

/** Ein fertig eingestellter Eintrag im Katalog - „App: Skripte“ statt „App“ und dann wählen. */
export interface WidgetVariant<C extends Record<string, unknown> = Record<string, unknown>> {
  /** Eindeutig im Katalog - der Titel ist es nicht immer (zwei Kacheln „Postiz“ gibt es wirklich). */
  key?: string;
  title: string;
  description?: string;
  icon?: IconName;
  config: Partial<C>;
}

/** Was ein Widget über sich meldet - die Kopfzeile seines Rahmens zeigt es. */
export interface WidgetStatus {
  tone: 'ok' | 'warning' | 'error' | 'neutral';
  label: string;
}

/** Was jede Widget-Komponente bekommt. */
export interface WidgetProps<C extends Record<string, unknown> = Record<string, unknown>> {
  /** Die Einstellungen dieses Exemplars, mit `defaults` aufgefüllt. */
  config: C;
  size: GridSize;
  /** Ob das Dashboard gerade bearbeitet wird - dann keine eigenen Klicks abfangen. */
  editing: boolean;
  /** Zustand für die Kopfzeile melden (Punkt und Text); `null` nimmt ihn weg. */
  report: (status: WidgetStatus | null) => void;
  /**
   * Die eigenen Einstellungen ändern und speichern - für Widgets, deren Inhalt
   * Einstellung ist (eine Aufgabenliste, ein Notizzettel).
   */
  setConfig: (patch: Partial<C>) => void;
}

/** Was die große Ansicht eines Widgets bekommt (`detail`). */
export interface WidgetDetailProps<C extends Record<string, unknown> = Record<string, unknown>> {
  /** Die Einstellungen dieses Exemplars, mit `defaults` aufgefüllt - dieselben wie im Widget. */
  config: C;
  /** Schließt die große Ansicht - etwa nach einem Klick auf einen Link. */
  close: () => void;
}

export interface WidgetDefinition<C extends Record<string, unknown> = Record<string, unknown>> {
  /**
   * Weltweit eindeutig, mit dem Modul vorn: `scripts.due`, `dashboard.clock`.
   * Unter diesem Namen steht das Widget in jeder gespeicherten Anordnung -
   * umbenennen heisst, dass es aus den Dashboards verschwindet.
   */
  type: string;
  /** Darf ein Schlüssel sein (`crm.widget.leads.title`) - gezeigt wird er mit `t()`. */
  title: string;
  /**
   * Der Titel eines Exemplars aus seinen Einstellungen - eine Kennzahl heisst
   * dann „Umsatz“ statt „Kennzahl“. Ein eigener Titel des Nutzers geht vor.
   */
  label?: (config: C) => string | undefined;
  /** Darf ein Schlüssel sein - gezeigt wird er mit `t()`. */
  description: string;
  icon: IconName;
  category: WidgetCategory;
  /** Passende Grössen, die erste ist die Vorgabe beim Hinzufügen. */
  sizes: WidgetSizeName[];
  minSize?: GridSize;
  maxSize?: GridSize;
  /** Die Komponente - erst geladen, wenn das Widget gezeigt wird. */
  load: () => Promise<{ default: Component<WidgetProps<C>> }>;
  /**
   * Die große Ansicht (Core 1.3.2, aus `openMoto-webdesk`): klein zeigt das Widget eine Übersicht,
   * ein Klick auf „Vergrößern“ in der Kopfzeile öffnet diese Komponente in einem Dialog. Erst
   * geladen, wenn sie geöffnet wird. Ohne `detail` gibt es den Knopf nicht.
   */
  detail?: () => Promise<{ default: Component<WidgetDetailProps<C>> }>;
  /**
   * Wohin „Alle anzeigen →“ in der Kopfzeile führt (Core 1.3.2, gelernt aus dem Dashboard von
   * „Kaufsignale“): die ganze Liste hinter der Übersicht. Fest oder aus den Einstellungen - eine
   * Auswertung führt zu ihrer Seite. Ohne Angabe gibt es den Link nicht.
   */
  href?: string | ((config: C) => string | undefined);
  /** Felder im Einstellungsdialog; ohne Felder hat das Widget keinen. */
  config?: WidgetConfigField[];
  /**
   * Welche Einstellungen eine Datei (Dashboard als YAML) setzen darf, mit Typ - für Felder,
   * die der Dialog nicht kennt (Listen, Gruppen von Links). Ohne Schema gelten die Felder aus
   * `config`; ohne beides nur einfache Werte. Der Titel (`title`) ist immer erlaubt.
   */
  configSchema?: Record<string, WidgetSchemaField>;
  defaults?: C;
  /**
   * Nur für Administratoren. Die Oberfläche blendet es sonst aus - geprüft
   * wird trotzdem am Server, an dem Endpunkt, den das Widget aufruft.
   */
  requires?: 'staff';
  /**
   * Zeigt Beispieldaten statt echter. Der Rahmen schreibt das sichtbar dazu,
   * damit niemand eine erfundene Zahl für eine echte hält.
   */
  sample?: boolean;
  /** Darf mehrfach auf einer Seite stehen? Vorgabe: ja. */
  multiple?: boolean;
  /**
   * `card` (Vorgabe): Rahmen mit Kopfzeile - Titel, Zustand, Menü.
   * `bare`: das Widget füllt die Karte selbst, ohne Kopfzeile - für Kacheln wie
   * eine App oder einen Link. Griff und Menü erscheinen beim Bearbeiten als
   * kleine Leiste darüber.
   */
  frame?: 'card' | 'bare';
  /**
   * Fertig eingestellte Einträge für den Katalog, zur Laufzeit gebildet. Ohne
   * Varianten steht das Widget einmal im Katalog.
   */
  variants?: () => WidgetVariant<C>[];
}

/**
 * Ein Widget, das es nicht mehr gibt, und wohin es gezogen ist. Das Dashboard tauscht es in
 * jeder gespeicherten Anordnung beim Laden aus, statt es als „nicht verfügbar“ stehen zu
 * lassen. Melden darf es nur das Modul, dem der alte Typ gehörte.
 */
export interface WidgetMove {
  /** Der alte Typ, mit dem Modulnamen vorn: `libreworkspace.app`. */
  from: string;
  /** Der neue Typ - auch eines anderen Moduls: `dashboard.app`. */
  to: string;
  /** Die alten Einstellungen in die neuen umschreiben; ohne bleiben sie, wie sie sind. */
  config?: (old: Record<string, unknown>) => Record<string, unknown>;
}

/** Das Ziel von „Alle anzeigen“ für ein Exemplar - nur Pfade der App, nie eine fremde Adresse. */
export function widgetHref<C extends Record<string, unknown>>(
  widget: Pick<WidgetDefinition<C>, 'href'> | undefined,
  config: C
): string | undefined {
  const href = typeof widget?.href === 'function' ? widget.href(config) : widget?.href;
  return appPath(href);
}

/** Eine Definition mit dem Modul, das sie angemeldet hat. */
export interface RegisteredWidget extends WidgetDefinition {
  module: string;
}

export class WidgetRegistryError extends Error {}

/**
 * Die Widgets aller Module zu einer Liste - oder laut scheitern, wenn zwei
 * denselben Typ melden. Laut aus demselben Grund wie bei Modulen: eine
 * gespeicherte Anordnung zeigte sonst still das falsche Widget.
 */
export function collectWidgets(
  entries: { id: string; widgets?: WidgetDefinition[] }[]
): RegisteredWidget[] {
  const seen = new Map<string, string>();
  const out: RegisteredWidget[] = [];
  for (const entry of entries) {
    for (const widget of entry.widgets ?? []) {
      const other = seen.get(widget.type);
      if (other) {
        throw new WidgetRegistryError(
          `Das Widget "${widget.type}" ist schon von "${other}" angemeldet.`
        );
      }
      if (!widget.type.startsWith(`${entry.id}.`)) {
        throw new WidgetRegistryError(
          `Das Widget "${widget.type}" muss mit dem Modulnamen beginnen: "${entry.id}.…".`
        );
      }
      seen.set(widget.type, entry.id);
      out.push({ ...widget, module: entry.id } as RegisteredWidget);
    }
  }
  return out;
}

/** Die Umzüge aller Module - laut scheitern, wenn eins einen fremden Typ umziehen will. */
export function collectWidgetMoves(entries: { id: string; widgetMoves?: WidgetMove[] }[]): WidgetMove[] {
  const out: WidgetMove[] = [];
  for (const entry of entries) {
    for (const move of entry.widgetMoves ?? []) {
      if (!move.from.startsWith(`${entry.id}.`)) {
        throw new WidgetRegistryError(
          `Den Umzug von "${move.from}" darf nur "${move.from.split('.')[0]}" melden, nicht "${entry.id}".`
        );
      }
      out.push(move);
    }
  }
  return out;
}

/** Die Grösse begrenzen: auf das Raster, und auf das, was das Widget zulässt. */
export function clampSize(size: GridSize, widget?: Pick<WidgetDefinition, 'minSize' | 'maxSize'>): GridSize {
  const min = widget?.minSize ?? { w: 2, h: 1 };
  const max = widget?.maxSize ?? { w: GRID_COLUMNS, h: MAX_ROWS };
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, Math.round(v)));
  return {
    w: clamp(size.w, Math.max(1, min.w), Math.min(GRID_COLUMNS, max.w)),
    h: clamp(size.h, Math.max(1, min.h), Math.min(MAX_ROWS, max.h))
  };
}

/** Die Einstellungen eines Exemplars: Vorgaben, darüber das Gespeicherte. */
export function widgetConfig(
  widget: Pick<WidgetDefinition, 'defaults'> | undefined,
  saved: Record<string, unknown> | undefined
): Record<string, unknown> {
  return { ...(widget?.defaults ?? {}), ...(saved ?? {}) };
}
