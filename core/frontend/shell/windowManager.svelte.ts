import { goto } from '$app/navigation';
import type { IconName } from './registry';
import { modules } from './registry.svelte';
import { restoreWindows, WindowStack, type Area, type ManagedWindow, type OpenSpec, type Rect, type WindowAction } from './windows';
import { appPath, ownPath, safeWebUrl } from '#core/design/safeHref.ts';

/**
 * Die offenen Fenster - der Zustand zu `windows.ts`.
 *
 * Er liegt im Core, gezeichnet wird im Desktop (Steckplatz `overlay`). So kann
 * jeder ein Fenster öffnen - das App-Menü, eine Kachel des Dashboards, später
 * libreworkspace -, ohne das Modul zu importieren, das zeichnet. Ohne Desktop
 * ist `available` falsch, und wer fragt, zeigt seinen Knopf nicht.
 *
 * Gespeichert wird im Speicher des Tabs (`sessionStorage`, unten); über Geräte hinweg je Konto
 * speichert der Desktop (`replace`, `snapshot`) - der Core kennt dafür kein Modul.
 */

/** Höhe der Kopfzeile (`h-12` in `Shell.svelte`); darunter liegt die Fläche der Fenster. */
export const HEADER_HEIGHT = 48;

function area(): Area {
  if (typeof window === 'undefined') return { width: 1280, height: 800 };
  return { width: window.innerWidth, height: Math.max(0, window.innerHeight - HEADER_HEIGHT) };
}

/**
 * Läuft die App in einem Rahmen derselben Herkunft - etwa als Seite in einem
 * Fenster? Dann zeichnet die Hülle weder Kopfzeile noch Fenster: Fenster in
 * Fenstern ergäben nur eine zweite Taskleiste im Rahmen.
 */
export function isEmbedded(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.self !== window.top;
  } catch {
    // Ein fremder Rahmen verweigert den Zugriff - eingebettet ist es trotzdem.
    return true;
  }
}

/**
 * Die offenen Fenster überleben das Neuladen: sie stehen im Speicher dieses Tabs
 * (`sessionStorage`), ein neuer Tab beginnt leer. Die Seiten in den Fenstern laufen im
 * Rahmen derselben Herkunft und teilen diesen Speicher - sie lesen und schreiben ihn nicht.
 */
const SESSION_KEY = 'modulstack.windows';

function stored(): ManagedWindow[] {
  if (typeof window === 'undefined' || isEmbedded()) return [];
  try {
    return restoreWindows(JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? '[]'));
  } catch {
    return [];
  }
}

const list = $state<ManagedWindow[]>(stored());
const stack = new WindowStack(list, area);

if (typeof window !== 'undefined' && !isEmbedded()) {
  $effect.root(() => {
    $effect(() => {
      const snapshot = JSON.stringify($state.snapshot(list));
      try {
        sessionStorage.setItem(SESSION_KEY, snapshot);
      } catch {
        // Speicher voll oder gesperrt - dann eben nur bis zum Neuladen.
      }
    });
  });
}
/** Knöpfe neben dem Titel je Fenster - Laufzeit, nicht in `ManagedWindow` (das ist Daten). */
const actions = $state<Record<string, WindowAction>>({});

/** Die Vorgaben der Fensterart einsetzen, wo der Öffnende nichts nennt. */
function withDefaults(spec: OpenSpec): OpenSpec {
  const art = modules.windows.find((w) => w.kind === spec.kind);
  if (!art) return spec;
  return {
    ...spec,
    title: spec.title || art.title,
    icon: spec.icon ?? art.icon,
    width: spec.width ?? art.size?.width,
    height: spec.height ?? art.size?.height
  };
}

export const windowManager = {
  /** Alle offenen Fenster in der Reihenfolge des Öffnens - für die Taskleiste. */
  get all(): ManagedWindow[] {
    return list;
  },
  get visible(): ManagedWindow[] {
    return stack.visible;
  },
  get topmost(): ManagedWindow | undefined {
    return stack.topmost;
  },
  get(id: string): ManagedWindow | undefined {
    return stack.get(id);
  },

  /** Ob ein Modul Fenster zeichnet. Ohne das öffnet nichts ein Fenster. */
  get available(): boolean {
    return modules.slot('overlay') !== null;
  },

  open(spec: OpenSpec): void {
    stack.open(withDefaults(spec));
  },
  toggle(spec: OpenSpec): void {
    stack.toggle(withDefaults(spec));
  },
  close(id: string): void {
    stack.close(id);
    delete actions[id];
  },
  /** Der Knopf neben dem Titel eines Fensters (`WindowProps.setAction`). */
  action(id: string): WindowAction | undefined {
    return actions[id];
  },
  setAction(id: string, action: WindowAction | null): void {
    if (action) actions[id] = action;
    else delete actions[id];
  },
  focus(id: string): void {
    stack.focus(id);
  },
  minimize(id: string): void {
    stack.minimize(id);
  },
  present(id: string): void {
    stack.present(id);
  },
  toggleMaximize(id: string): void {
    stack.toggleMaximize(id);
  },
  setGeometry(id: string, rect: Partial<Rect>): void {
    stack.setGeometry(id, rect);
  },
  setTitle(id: string, title: string): void {
    stack.setTitle(id, title);
  },
  closeAll(): void {
    stack.closeAll();
    for (const id of Object.keys(actions)) delete actions[id];
  },
  /**
   * Die Fenster durch gespeicherte ersetzen - der Desktop lädt so die Fenster des Kontos
   * (Desktop 0.4). Geprüft wie der Speicher des Tabs (`restoreWindows`).
   */
  replace(raw: unknown): void {
    stack.replace(raw);
    const offen = new Set(list.map((w) => w.id));
    for (const id of Object.keys(actions)) if (!offen.has(id)) delete actions[id];
  },
  /** Eine schlichte Kopie der Fenster - zum Speichern, ohne `$state`. */
  snapshot(): ManagedWindow[] {
    return $state.snapshot(list) as ManagedWindow[];
  },

  /**
   * Eine Seite der App im Fenster öffnen - in der Fensterart mit `opensPages`.
   * Gibt es keine, oder zeichnet niemand Fenster, geht es einfach dorthin.
   */
  openPage(page: { href: string; title: string; icon?: IconName }): void {
    // Nur Pfade dieser App - `//host` oder `/\host` wären eine fremde Seite im Rahmen für Seiten.
    const href = appPath(page.href);
    if (!href) return;
    const art = this.available ? modules.windows.find((w) => w.opensPages) : undefined;
    if (!art) {
      void goto(href);
      return;
    }
    this.open({
      id: `page:${href}`,
      kind: art.kind,
      title: page.title,
      icon: page.icon,
      params: { href }
    });
  },

  /**
   * Eine fremde Adresse im Fenster öffnen - in der Fensterart mit `opensLinks`.
   * Gibt es keine, geht sie in einem neuen Tab auf.
   *
   * `jump`: die Adresse ist eine bestimmte Stelle (etwa die API-Schlüssel einer App); das
   * Fenster zeigt dann „Zu … springen“, falls man nach einer Anmeldung woanders landet.
   * `rect`: wohin das Fenster soll. Rückgabe: ob es ein Fenster wurde (sonst ein Tab).
   */
  openLink(link: { url: string; title: string; icon?: IconName; jump?: string; rect?: Partial<Rect> }): boolean {
    // Nur Webadressen - eine `javascript:`-Adresse als iframe-`src` liefe im Ursprung der App.
    const url = safeWebUrl(link.url);
    if (!url) return false;
    // Eine Adresse der App selbst ist eine Seite - nie ein Rahmen für fremde Seiten (Sandbox).
    const own = typeof window === 'undefined' ? undefined : ownPath(url, window.location.origin);
    if (own) {
      this.openPage({ href: own, title: link.title, icon: link.icon });
      return this.available && modules.windows.some((w) => w.opensPages);
    }
    const art = this.available ? modules.windows.find((w) => w.opensLinks) : undefined;
    if (!art) {
      window.open(url, '_blank', 'noopener,noreferrer');
      return false;
    }
    const id = `link:${url}`;
    this.open({
      id,
      kind: art.kind,
      title: link.title,
      icon: link.icon,
      params: link.jump ? { url, jump: link.jump } : { url }
    });
    if (link.rect) this.setGeometry(id, link.rect);
    return true;
  }
};
