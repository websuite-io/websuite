/**
 * Tastenkürzel des Desktops (Desktop 0.4) - nur das Rechenbare, geprüft in `shortcuts.test.ts`.
 *
 * Alle mit **Alt+Umschalt** (am Mac Wahl+Umschalt): das belegt kein Browser für sich (Alt+Pfeil
 * ist Zurück/Vor, Strg+… gehört dem Browser, Strg+Wahl am Mac VoiceOver, Einfügen und Feststell
 * NVDA/JAWS), und gelesen wird `code`, nicht `key` - am Mac schreibt Wahl+Umschalt+N „˜“, die
 * Taste bleibt `KeyN`. In Eingabefeldern gilt keines: dort markiert Wahl+Umschalt+Pfeil Wörter.
 *
 * Dazu `?` für die Übersicht - ein einzelnes Zeichen, deshalb nur außerhalb von Eingabefeldern
 * und, wie alle, abschaltbar (WCAG 2.1.4).
 */

export type ShortcutAction =
  | 'next'
  | 'previous'
  | 'close'
  | 'snapLeft'
  | 'snapRight'
  | 'maximize'
  | 'minimize'
  | 'move'
  | 'overview';

export interface Shortcut {
  action: ShortcutAction;
  /** Die Tasten zum Anzeigen, ohne Alt+Umschalt davor (`chord`). */
  key: string;
  /** Mit Alt+Umschalt davor. */
  chord: boolean;
}

/** Die Liste für die Übersicht - in dieser Reihenfolge. */
export const SHORTCUTS: readonly Shortcut[] = [
  { action: 'next', key: 'N', chord: true },
  { action: 'previous', key: 'P', chord: true },
  { action: 'close', key: 'W', chord: true },
  { action: 'snapLeft', key: '←', chord: true },
  { action: 'snapRight', key: '→', chord: true },
  { action: 'maximize', key: '↑', chord: true },
  { action: 'minimize', key: '↓', chord: true },
  { action: 'move', key: 'M', chord: true },
  { action: 'overview', key: '?', chord: false }
];

const CHORDS: Record<string, ShortcutAction> = {
  KeyN: 'next',
  KeyP: 'previous',
  KeyW: 'close',
  ArrowLeft: 'snapLeft',
  ArrowRight: 'snapRight',
  ArrowUp: 'maximize',
  ArrowDown: 'minimize',
  KeyM: 'move'
};

export interface KeyLike {
  key: string;
  code: string;
  altKey: boolean;
  shiftKey: boolean;
  ctrlKey: boolean;
  metaKey: boolean;
}

/** Ein Kürzel mit Alt+Umschalt - das, was ein Fenster mit einer Seite der App weiterreicht. */
export function isChord(event: KeyLike): boolean {
  return event.altKey && event.shiftKey && !event.ctrlKey && !event.metaKey && event.code in CHORDS;
}

/** Welches Kürzel die Taste ist - oder keins. Ob es gilt (an, nicht im Eingabefeld), prüft der Aufrufer. */
export function matchShortcut(event: KeyLike): ShortcutAction | null {
  if (isChord(event)) return CHORDS[event.code];
  if (event.key === '?' && !event.altKey && !event.ctrlKey && !event.metaKey) return 'overview';
  return null;
}

/** Was nur so aussieht wie ein Eingabefeld, nimmt keine Zeichen - Knöpfe, Häkchen, Regler. */
const NOT_TEXT = new Set(['button', 'submit', 'reset', 'checkbox', 'radio', 'range', 'color', 'file', 'image']);

/** Steht der Fokus in etwas, das Text nimmt? Dann gilt kein Kürzel. */
export function isEditable(target: unknown): boolean {
  if (!target || typeof target !== 'object') return false;
  const el = target as { tagName?: string; type?: string; isContentEditable?: boolean; getAttribute?: (n: string) => string | null };
  if (el.isContentEditable) return true;
  const tag = (el.tagName ?? '').toLowerCase();
  if (tag === 'textarea' || tag === 'select') return true;
  if (tag === 'input') return !NOT_TEXT.has((el.type ?? 'text').toLowerCase());
  const role = el.getAttribute?.('role');
  return role === 'textbox' || role === 'combobox' || role === 'searchbox';
}

/** Das nächste (oder vorige) Fenster, in der Reihenfolge der Taskleiste - minimierte eingeschlossen. */
export function cycleWindow(ids: readonly string[], current: string | undefined, step: 1 | -1): string | null {
  if (!ids.length) return null;
  const index = current === undefined ? -1 : ids.indexOf(current);
  if (index < 0) return step === 1 ? ids[0] : ids[ids.length - 1];
  return ids[(index + step + ids.length) % ids.length];
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** So weit rückt ein Fenster je Pfeiltaste; mit Umschalt ändert sich die Größe um so viel. */
export const NUDGE = 16;

/**
 * Ein Fenster mit der Tastatur verschieben oder (`resize`) seine Größe ändern - wie unter Windows
 * nach Alt+Leertaste, „Verschieben“. Begrenzt wird danach im Core (`setGeometry`).
 */
export function nudge(rect: Rect, key: string, resize: boolean, step = NUDGE): Rect | null {
  const next = { ...rect };
  const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[key];
  if (!d) return null;
  if (resize) {
    next.width += d[0];
    next.height += d[1];
  } else {
    next.x += d[0];
    next.y += d[1];
  }
  return next;
}
