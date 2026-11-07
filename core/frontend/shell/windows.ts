import type { Component } from 'svelte';
import type { IconName } from './registry';
import { appPath } from '#core/design/safeHref.ts';

/**
 * Fenster - der Vertrag zwischen den Modulen, die Fenster öffnen, und dem
 * Modul, das sie zeichnet (`desktop`).
 *
 * Wie bei den Widgets meldet ein Modul **Fensterarten** an (`windows` in
 * `register()`); ein geöffnetes Fenster trägt nur die Art und seine `params`,
 * nie die Komponente selbst. So bleibt der Zustand schlicht, und wer ein
 * Fenster öffnet, zieht die Komponente nicht in sein Bündel.
 *
 * Übernommen aus dem Fenster-Manager des WebSuite-Frontends
 * (`src/lib/windows/manager.svelte.ts`). Was dort eine feste Liste war
 * (`admin | iframe | app | tasks`), ist hier die Registry; die Felder, die nur
 * eine Art brauchte (`url`, `appId`, `section`), sind `params`.
 *
 * Hier steht nur das Rechenbare, ohne `$state` - geprüft in `windows.test.ts`.
 * Den Zustand hält `windowManager.svelte.ts`.
 */

/**
 * Ein Knopf neben dem Titel - etwa „Zu API-Schlüssel springen“ in einem Fenster, das eine Stelle
 * einer fremden App zeigt. Laufzeit-Zustand, wird nicht gespeichert.
 */
export interface WindowAction {
  label: string;
  run: () => void;
  /** Hervorheben - etwa wenn die Seite im Fenster gewechselt hat und man woanders sein könnte. */
  highlight?: boolean;
}

/** Was die Komponente einer Fensterart bekommt. */
export interface WindowProps<P extends Record<string, unknown> = Record<string, unknown>> {
  params: P;
  /** Den Titel in Titelleiste und Taskleiste ändern. */
  setTitle: (title: string) => void;
  /** Einen Knopf neben dem Titel zeigen - `null` nimmt ihn weg. */
  setAction: (action: WindowAction | null) => void;
  close: () => void;
}

export interface WindowDefinition<P extends Record<string, unknown> = Record<string, unknown>> {
  /** Weltweit eindeutig, mit dem Modul vorn: `desktop.page`. */
  kind: string;
  /** Vorgabe für die Titelleiste, wenn der Öffnende keinen nennt. */
  title: string;
  icon?: IconName;
  /** Die Komponente - erst geladen, wenn ein Fenster dieser Art aufgeht. */
  load: () => Promise<{ default: Component<WindowProps<P>> }>;
  /** Vorgabegrösse in Pixeln. */
  size?: { width: number; height: number };
  /**
   * Diese Art zeigt eine Seite der App (`params.href`). Höchstens eine Art
   * darf das; `windows.openPage()` nimmt sie, ohne ihr Modul zu kennen.
   */
  opensPages?: boolean;
  /**
   * Diese Art zeigt eine fremde Adresse (`params.url`). Höchstens eine Art
   * darf das; `windows.openLink()` nimmt sie.
   */
  opensLinks?: boolean;
}

/** Eine Definition mit dem Modul, das sie angemeldet hat. */
export interface RegisteredWindow extends WindowDefinition {
  module: string;
}

export class WindowRegistryError extends Error {}

/**
 * Die Fensterarten aller Module zu einer Liste - oder laut scheitern: bei einer
 * doppelten Art, einer ohne Modulnamen vorn, oder einer zweiten mit
 * `opensPages` bzw. `opensLinks`. Laut aus demselben Grund wie bei Widgets.
 */
export function collectWindows(
  entries: { id: string; windows?: WindowDefinition[] }[]
): RegisteredWindow[] {
  const seen = new Map<string, string>();
  let pages: string | null = null;
  let links: string | null = null;
  const out: RegisteredWindow[] = [];
  for (const entry of entries) {
    for (const win of entry.windows ?? []) {
      const other = seen.get(win.kind);
      if (other) {
        throw new WindowRegistryError(`Die Fensterart "${win.kind}" ist schon von "${other}" angemeldet.`);
      }
      if (!win.kind.startsWith(`${entry.id}.`)) {
        throw new WindowRegistryError(
          `Die Fensterart "${win.kind}" muss mit dem Modulnamen beginnen: "${entry.id}.…".`
        );
      }
      if (win.opensPages) {
        if (pages) {
          throw new WindowRegistryError(
            `Seiten öffnet schon "${pages}" - "${win.kind}" darf es nicht auch.`
          );
        }
        pages = win.kind;
      }
      if (win.opensLinks) {
        if (links) {
          throw new WindowRegistryError(`Adressen öffnet schon "${links}" - "${win.kind}" darf es nicht auch.`);
        }
        links = win.kind;
      }
      seen.set(win.kind, entry.id);
      out.push({ ...win, module: entry.id } as RegisteredWindow);
    }
  }
  return out;
}

export type WindowState = 'normal' | 'minimized' | 'maximized';

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Die Fläche, auf der Fenster liegen - unter der Kopfzeile, so breit wie der Schirm. */
export interface Area {
  width: number;
  height: number;
}

export interface ManagedWindow extends Rect {
  id: string;
  kind: string;
  title: string;
  icon?: IconName;
  params: Record<string, unknown>;
  state: WindowState;
  z: number;
  /** Die Lage vor dem Maximieren, damit Wiederherstellen sie zurückbringt. */
  restore: Rect | null;
}

export interface OpenSpec {
  /** Wer dasselbe Fenster zweimal öffnet, holt das erste nach vorn. */
  id: string;
  kind: string;
  title: string;
  icon?: IconName;
  params?: Record<string, unknown>;
  width?: number;
  height?: number;
}

export const MIN_WIDTH = 360;
export const MIN_HEIGHT = 240;
/** So viel der Titelleiste bleibt erreichbar, was immer man tut. */
export const KEEP_VISIBLE = 120;
/** Höhe der Titelleiste - im Gleichschritt mit `Window.svelte` im Desktop. */
export const TITLEBAR_HEIGHT = 32;
export const DEFAULT_SIZE = { width: 960, height: 620 };
/** Um so viel rückt ein neues Fenster, wenn an seiner Stelle schon eines liegt. */
export const CASCADE = 32;

/**
 * Der Stapel der Fenster: öffnen, schliessen, nach vorn, minimieren,
 * maximieren, verschieben.
 *
 * Arbeitet auf der Liste, die er bekommt, und verändert sie an Ort und Stelle
 * (`push`, `splice`, Felder setzen) - nie durch Zuweisen einer neuen Liste. So
 * kann `windowManager.svelte.ts` ihm ein `$state`-Feld geben und bleibt
 * reaktiv, und der Test gibt ihm ein gewöhnliches Feld.
 */
export class WindowStack {
  constructor(
    readonly windows: ManagedWindow[],
    private readonly area: () => Area
  ) {}

  get(id: string): ManagedWindow | undefined {
    return this.windows.find((w) => w.id === id);
  }

  /**
   * Die Fenster auf dem Schirm, in der Reihenfolge des Öffnens.
   *
   * Bewusst **nicht** nach `z` sortiert: gestapelt wird mit `z-index`, und ein
   * Umsortieren verschöbe bei jedem Fokuswechsel DOM-Knoten - das kann einen
   * laufenden Pointer-Capture verlieren und ein Ziehen im ersten Moment abbrechen.
   */
  get visible(): ManagedWindow[] {
    return this.windows.filter((w) => w.state !== 'minimized');
  }

  /** Das Fenster vorn: das sichtbare mit dem höchsten `z`. */
  get topmost(): ManagedWindow | undefined {
    return this.visible.reduce<ManagedWindow | undefined>(
      (best, win) => (best === undefined || win.z > best.z ? win : best),
      undefined
    );
  }

  /** Klick in der Taskleiste, wie unter Windows: öffnen, nach vorn, oder minimieren, wenn es vorn ist. */
  toggle(spec: OpenSpec): void {
    const win = this.get(spec.id);
    if (!win) return this.open(spec);
    if (win.state === 'minimized') return this.present(spec.id);
    if (this.topmost?.id === spec.id) return this.minimize(spec.id);
    this.focus(spec.id);
  }

  open(spec: OpenSpec): void {
    const existing = this.get(spec.id);
    if (existing) {
      if (existing.state === 'minimized') existing.state = 'normal';
      // Neue Parameter gelten auch für ein offenes Fenster - so springt ein
      // zweiter Klick auf „Dateien“ in den Bereich, statt nur nach vorn zu holen.
      if (spec.params) existing.params = { ...existing.params, ...spec.params };
      this.focus(spec.id);
      return;
    }

    const area = this.area();
    const width = Math.max(Math.min(spec.width ?? DEFAULT_SIZE.width, area.width - 48), Math.min(MIN_WIDTH, area.width));
    const height = Math.max(
      Math.min(spec.height ?? DEFAULT_SIZE.height, area.height - 48),
      Math.min(MIN_HEIGHT, area.height)
    );

    let x = Math.max(16, Math.round((area.width - width) / 2));
    let y = Math.max(16, Math.round((area.height - height) / 2) - 24);
    // Gestaffelt, wenn dort schon eines liegt: zwei gleich grosse Fenster
    // genau übereinander sähen aus wie eines, das untere wäre nicht zu greifen.
    while (
      this.windows.some((w) => w.state !== 'minimized' && w.x === x && w.y === y) &&
      x + width + CASCADE <= area.width &&
      y + height + CASCADE <= area.height
    ) {
      x += CASCADE;
      y += CASCADE;
    }

    this.windows.push({
      id: spec.id,
      kind: spec.kind,
      title: spec.title,
      icon: spec.icon,
      params: spec.params ?? {},
      state: 'normal',
      x,
      y,
      width,
      height,
      z: this.windows.length + 1,
      restore: null
    });
  }

  close(id: string): void {
    const index = this.windows.findIndex((w) => w.id === id);
    if (index >= 0) this.windows.splice(index, 1);
  }

  /**
   * Nach vorn holen. `z` wird jedes Mal auf 1…n neu gezählt statt
   * hochgezählt - ein immer weiter wachsender Zähler stiege irgendwann über die
   * Ebene der Kopfzeile.
   */
  focus(id: string): void {
    const win = this.get(id);
    if (!win) return;
    const others = this.windows.filter((w) => w.id !== id).sort((a, b) => a.z - b.z);
    others.forEach((other, index) => (other.z = index + 1));
    win.z = others.length + 1;
  }

  minimize(id: string): void {
    const win = this.get(id);
    if (win) win.state = 'minimized';
  }

  /** Aus der Taskleiste: zurückholen und nach vorn. */
  present(id: string): void {
    const win = this.get(id);
    if (!win) return;
    if (win.state === 'minimized') win.state = 'normal';
    this.focus(id);
  }

  toggleMaximize(id: string): void {
    const win = this.get(id);
    if (!win) return;
    if (win.state === 'maximized') {
      if (win.restore) Object.assign(win, win.restore);
      win.restore = null;
      win.state = 'normal';
    } else {
      win.restore = { x: win.x, y: win.y, width: win.width, height: win.height };
      win.state = 'maximized';
    }
    this.focus(id);
  }

  setTitle(id: string, title: string): void {
    const win = this.get(id);
    if (win) win.title = title;
  }

  /** Eine neue Lage übernehmen - begrenzt, damit das Fenster bedienbar bleibt. */
  setGeometry(id: string, rect: Partial<Rect>): void {
    const win = this.get(id);
    if (!win || win.state === 'maximized') return;
    const area = this.area();
    const width = Math.max(MIN_WIDTH, Math.min(rect.width ?? win.width, area.width));
    const height = Math.max(MIN_HEIGHT, Math.min(rect.height ?? win.height, area.height));
    win.width = width;
    win.height = height;
    win.x = Math.min(Math.max(rect.x ?? win.x, KEEP_VISIBLE - width), area.width - KEEP_VISIBLE);
    // Die Titelleiste bleibt auf der Fläche - sonst verschwände sie unter der
    // Unterkante, und das Fenster liesse sich nicht mehr greifen.
    win.y = Math.min(Math.max(rect.y ?? win.y, 0), Math.max(0, area.height - TITLEBAR_HEIGHT));
  }

  closeAll(): void {
    this.windows.splice(0, this.windows.length);
  }

  /**
   * Alle Fenster durch gespeicherte ersetzen - etwa die des Kontos vom Server (Desktop 0.4).
   * Was kommt, ist Eingabe und geht durch {@link restoreWindows}; an Ort und Stelle wie alles hier.
   * `z` wird auf 1…n neu gezählt, eine doppelte Kennung zählt einmal.
   */
  replace(raw: unknown): void {
    const seen = new Set<string>();
    const next = restoreWindows(raw).filter((w) => !seen.has(w.id) && seen.add(w.id));
    [...next].sort((a, b) => a.z - b.z).forEach((w, index) => (w.z = index + 1));
    this.windows.splice(0, this.windows.length, ...next);
  }
}

/** Ein Pfad der App - nie `//andere.seite` oder eine volle Adresse. */
export function isAppPath(value: unknown): value is string {
  return appPath(value) !== undefined;
}

function isRect(value: unknown): value is Rect {
  if (!value || typeof value !== 'object') return false;
  const r = value as Record<string, unknown>;
  return ['x', 'y', 'width', 'height'].every((k) => typeof r[k] === 'number' && Number.isFinite(r[k]));
}

/**
 * Die Fenster aus dem Speicher des Tabs (`sessionStorage`) - nach dem Neuladen wieder da.
 *
 * Was dort steht, ist Eingabe: nur vollständige Fenster kommen zurück, und eine Seite im
 * Fenster (`params.href`) nur als Pfad der App - sie wird zur `src` eines Rahmens. Fremde
 * Adressen (`params.url`) prüft das Link-Fenster selbst (`safeWebUrl`).
 */
export function restoreWindows(raw: unknown): ManagedWindow[] {
  if (!Array.isArray(raw)) return [];
  const states: WindowState[] = ['normal', 'minimized', 'maximized'];
  return raw.flatMap((item): ManagedWindow[] => {
    if (!item || typeof item !== 'object' || !isRect(item)) return [];
    const w = item as unknown as Record<string, unknown>;
    if (typeof w.id !== 'string' || typeof w.kind !== 'string' || typeof w.title !== 'string') return [];
    if (typeof w.z !== 'number' || !states.includes(w.state as WindowState)) return [];
    const params = w.params && typeof w.params === 'object' && !Array.isArray(w.params) ? (w.params as Record<string, unknown>) : {};
    if ('href' in params && !isAppPath(params.href)) return [];
    return [
      {
        id: w.id,
        kind: w.kind,
        title: w.title,
        icon: typeof w.icon === 'string' ? (w.icon as IconName) : undefined,
        params,
        state: w.state as WindowState,
        z: w.z,
        x: w.x as number,
        y: w.y as number,
        width: w.width as number,
        height: w.height as number,
        restore: isRect(w.restore) ? { x: w.restore.x, y: w.restore.y, width: w.restore.width, height: w.restore.height } : null
      }
    ];
  });
}
