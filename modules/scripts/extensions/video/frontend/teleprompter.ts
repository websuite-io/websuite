/**
 * Die Rechnung hinter dem Teleprompter (`scripts.video`) - ohne Browser, damit sie Tests hat.
 *
 * Das Tempo steht in Wörtern pro Minute, nicht in Pixeln: so denkt, wer vorträgt, und es bleibt
 * gleich, wenn die Schrift größer wird. Aus Wörtern, Tempo und der Höhe, die zu rollen ist, folgt,
 * wie viele Pixel je Sekunde der Text steigt.
 */

export const MIN_WPM = 60;
export const MAX_WPM = 220;
export const WPM_STEP = 10;
export const DEFAULT_WPM = 130;

export const MIN_FONT = 20;
export const MAX_FONT = 72;
export const FONT_STEP = 4;
export const DEFAULT_FONT = 36;
/** Am Handy (schmaler als 640 px), solange niemand selbst gewählt hat. */
export const NARROW_FONT = 28;

export interface PrompterSettings {
  wpm: number;
  fontSize: number;
  mirror: boolean;
}

export const DEFAULT_SETTINGS: PrompterSettings = { wpm: DEFAULT_WPM, fontSize: DEFAULT_FONT, mirror: false };

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

export const clampWpm = (wpm: number) => clamp(Math.round(Number(wpm) || DEFAULT_WPM), MIN_WPM, MAX_WPM);
export const clampFont = (size: number) => clamp(Math.round(Number(size) || DEFAULT_FONT), MIN_FONT, MAX_FONT);

/** Gespeicherte Einstellungen lesen - was nicht passt, wird zur Vorgabe. */
export function readSettings(raw: string | null | undefined): PrompterSettings {
  try {
    const parsed = raw ? (JSON.parse(raw) as Partial<PrompterSettings>) : {};
    return {
      wpm: clampWpm(parsed.wpm ?? DEFAULT_WPM),
      fontSize: clampFont(parsed.fontSize ?? DEFAULT_FONT),
      mirror: parsed.mirror === true
    };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

/** Wie viele Pixel je Sekunde: die ganze Höhe in der Zeit, die die Wörter bei diesem Tempo brauchen. */
export function pixelsPerSecond(scrollable: number, words: number, wpm: number): number {
  if (scrollable <= 0 || words <= 0) return 0;
  const seconds = (words / clampWpm(wpm)) * 60;
  return scrollable / seconds;
}

/** Ungefähre Dauer in Sekunden - für die Anzeige „etwa 2:30“. */
export const readingSeconds = (words: number, wpm: number) => (words <= 0 ? 0 : Math.round((words / clampWpm(wpm)) * 60));

export const formatSeconds = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(Math.max(0, Math.round(seconds)) % 60).padStart(2, '0')}`;

export type PrompterAction =
  | 'toggle'
  | 'faster'
  | 'slower'
  | 'back'
  | 'forward'
  | 'start'
  | 'bigger'
  | 'smaller'
  | 'mirror';

/**
 * Welche Taste was tut. Leertaste startet und hält an, ↑/↓ ändern das Tempo, ←/→ springen ein Stück
 * zurück oder vor, Pos1 an den Anfang, +/− ändern die Schrift, M spiegelt.
 */
export function actionForKey(key: string): PrompterAction | null {
  switch (key) {
    case ' ':
    case 'Spacebar':
      return 'toggle';
    case 'ArrowUp':
      return 'faster';
    case 'ArrowDown':
      return 'slower';
    case 'ArrowLeft':
    case 'PageUp':
      return 'back';
    case 'ArrowRight':
    case 'PageDown':
      return 'forward';
    case 'Home':
      return 'start';
    case '+':
    case '=':
      return 'bigger';
    case '-':
      return 'smaller';
    case 'm':
    case 'M':
      return 'mirror';
    default:
      return null;
  }
}

/**
 * Soll die Seite eine Taste nehmen? Nicht, wenn sie in einem Feld, einem Knopf oder einem Regler
 * landet - dort hat sie schon eine Bedeutung (die Leertaste drückt den Knopf, die Pfeile schieben
 * den Regler).
 */
export function pageTakesKey(target: { tagName?: string; isContentEditable?: boolean; getAttribute?: (name: string) => string | null } | null): boolean {
  if (!target) return true;
  if (target.isContentEditable) return false;
  const tag = (target.tagName ?? '').toLowerCase();
  if (['input', 'textarea', 'select', 'button', 'a', 'video', 'audio'].includes(tag)) return false;
  const role = target.getAttribute?.('role') ?? '';
  return !['slider', 'button', 'switch', 'checkbox', 'menuitem', 'option', 'combobox', 'textbox'].includes(role);
}
