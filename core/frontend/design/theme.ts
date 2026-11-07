import { get, writable } from 'svelte/store';
import { browser } from '$app/env';
import type { Brightness, Mode } from '#core/platform/types.ts';

/**
 * Helligkeit: die Einstellung, und was daraus gerade zu sehen ist.
 *
 * Zwei Dinge, nicht eines - und sie auseinanderzuhalten ist der Punkt:
 *
 * - **`brightness`** ist die *Einstellung*: `system`, `light` oder `dark`. Sie
 *   gehört ans Konto, denn „dunkel" heisst auf jedem Rechner dunkel.
 * - **`theme`** ist die *Ansicht*: `light` oder `dark`, abgeleitet. Bei
 *   `system` folgt sie dem Betriebssystem und ändert sich, ohne dass jemand
 *   etwas eingestellt hätte.
 *
 * Deshalb darf nur `brightness` in den Vergleich „ungespeichert?" eingehen.
 * Täte `theme` es, würde ein Sonnenaufgang im Betriebssystem als
 * ungespeicherte Änderung gemeldet.
 *
 * Vorher lagen hier nur zwei Werte. Wer einmal geklickt hatte, erreichte
 * „folge dem System" **nie wieder** - es gab keinen Wert dafür.
 *
 * ### Drei Ebenen, wie beim Design
 *
 * | Ebene       | Wo                        | Wofür                     |
 * |-------------|---------------------------|---------------------------|
 * | Vorschau    | `.dark` auf `<html>`      | was man **jetzt** sieht   |
 * | Vorab-Kopie | `localStorage['theme']`   | kein Aufblitzen beim Laden|
 * | Wahrheit    | `user_settings.brightness`| was **gilt**              |
 *
 * `set()` macht die Vorschau, `persist()` die Vorab-Kopie. Die Wahrheit schreibt
 * der Aufrufer: der Kopfzeilen-Knopf sofort, die Einstellungsseite erst auf
 * „Speichern". Ein Store, zwei Aufrufer, zwei Richtlinien - und die Richtlinie
 * gehört dem Aufrufer, nicht dem Store. Dass dieser Store nichts vom Netz weiss,
 * ist Absicht: so bleibt er eine Ansichtssache und keine Datenschicht.
 */

const STORAGE_KEY = 'theme';

function isBrightness(value: unknown): value is Brightness {
  return value === 'system' || value === 'light' || value === 'dark';
}

/** Was das Betriebssystem gerade möchte. */
function systemPrefersDark(): boolean {
  if (!browser) return false;
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
}

export function resolveMode(value: Brightness): Mode {
  if (value === 'dark') return 'dark';
  if (value === 'light') return 'light';
  return systemPrefersDark() ? 'dark' : 'light';
}

function stored(): Brightness {
  if (!browser) return 'system';
  const raw = localStorage.getItem(STORAGE_KEY);
  // Ein Stand von vor der dritten Möglichkeit: dort stand nur hell oder dunkel,
  // und beides bleibt gültig.
  return isBrightness(raw) ? raw : 'system';
}

function paint(mode: Mode) {
  if (!browser) return;
  document.documentElement.classList.toggle('dark', mode === 'dark');
}

const brightnessStore = writable<Brightness>(stored());
const modeStore = writable<Mode>(resolveMode(stored()));

function apply(value: Brightness) {
  const mode = resolveMode(value);
  brightnessStore.set(value);
  modeStore.set(mode);
  paint(mode);
}

export const brightness = {
  subscribe: brightnessStore.subscribe,

  /** Anwenden: Vorschau auf dem Schirm, sonst nichts. */
  set: (value: Brightness) => apply(value),

  /** Festschreiben im Browser - die Kopie, die `app.html` vor dem Zeichnen liest. */
  persist: (value: Brightness) => {
    if (!browser) return;
    try {
      localStorage.setItem(STORAGE_KEY, value);
    } catch {
      /* Privates Fenster: dann gilt es eben nur für diese Sitzung. */
    }
  },

  /**
   * Falls das Inline-Skript in `app.html` nicht gelaufen ist - und um den
   * Horcher auf das Betriebssystem anzuhängen.
   *
   * Den Horcher gab es vorher **nirgends**. Ohne ihn folgte „System" dem System
   * nur im Moment des Ladens, und ein Wechsel von hell auf dunkel im
   * Betriebssystem kam erst beim nächsten Neuladen an.
   */
  initialize: (): (() => void) => {
    const value = stored();
    apply(value);

    if (!browser) return () => {};

    const query = window.matchMedia('(prefers-color-scheme: dark)');
    const onchange = () => {
      // Nur bei `system` - wer hell oder dunkel gewählt hat, hat damit gesagt,
      // dass das Betriebssystem ihn hier nichts angeht.
      if (get(brightnessStore) === 'system') apply('system');
    };
    query.addEventListener('change', onchange);
    return () => query.removeEventListener('change', onchange);
  }
};

/**
 * Die Ansicht: hell oder dunkel, nur lesbar.
 *
 * Nur lesbar mit Absicht. Wer hier schreiben könnte, würde die Ansicht gegen
 * die Einstellung setzen - und beim nächsten Anwenden von `brightness` wäre es
 * wieder weg, ohne dass jemand sähe, warum.
 */
export const theme = { subscribe: modeStore.subscribe };

/**
 * Der Umschalter in der Kopfzeile.
 *
 * Schaltet zwischen hell und dunkel, nicht durch alle drei: ein Knopf, der
 * manchmal „System" trifft, tut bei jedem zweiten Druck scheinbar nichts. „Folge
 * dem System" wählt man in den Einstellungen, wo es als eigene Möglichkeit
 * dasteht.
 */
export function nextBrightness(): Brightness {
  return get(modeStore) === 'dark' ? 'light' : 'dark';
}
