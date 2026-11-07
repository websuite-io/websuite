import { writable } from 'svelte/store';
import { browser } from '$app/env';

/**
 * Die Markenfarbe, umschaltbar.
 *
 * Gesetzt wird nur ein Attribut auf `<html>` - was die Farbe dann bedeutet,
 * steht in `app.css`. Ein anderes Projekt tauscht dort die Liste aus und ist
 * fertig.
 *
 * Sie gehört ans **Konto**, nicht an dieses Gerät: „blau" heisst auf jedem
 * Rechner orange. Der `localStorage` hält nur eine Vorab-Kopie, damit die Farbe
 * vor dem ersten Zeichnen steht und nicht sichtbar umspringt.
 *
 * Deshalb dieselbe Teilung wie bei der Helligkeit - siehe `theme.ts`:
 * `set()` wendet an, `persist()` schreibt die Kopie, und die Wahrheit in
 * `user_settings.accent` schreibt der Aufrufer, wenn er dafür zuständig ist.
 */
// `label` ist der deutsche Name, `labelKey` der Schlüssel für `t()` - angezeigt
// wird `t(labelKey)`, damit der Name der Sprache folgt.
export const ACCENTS = [
  { id: 'blau', label: 'Blau', labelKey: 'ui.accent.blue' },
  { id: 'orange', label: 'Orange', labelKey: 'ui.accent.orange' },
  { id: 'gruen', label: 'Grün', labelKey: 'ui.accent.green' },
  { id: 'violett', label: 'Violett', labelKey: 'ui.accent.violet' },
  { id: 'rose', label: 'Rosé', labelKey: 'ui.accent.rose' },
  { id: 'neutral', label: 'Neutral', labelKey: 'ui.accent.neutral' }
] as const;

export type Accent = (typeof ACCENTS)[number]['id'];

export const DEFAULT_ACCENT: Accent = 'blau';

const STORAGE_KEY = 'accent';

export function isAccent(value: unknown): value is Accent {
  return ACCENTS.some((accent) => accent.id === value);
}

function stored(): Accent {
  if (!browser) return DEFAULT_ACCENT;
  const value = localStorage.getItem(STORAGE_KEY);
  return isAccent(value) ? value : DEFAULT_ACCENT;
}

function paint(value: Accent) {
  if (!browser) return;
  document.documentElement.dataset.accent = value;
}

const store = writable<Accent>(stored());

export const accent = {
  subscribe: store.subscribe,

  /** Anwenden: Vorschau auf dem Schirm, sonst nichts. */
  set: (value: Accent) => {
    store.set(value);
    paint(value);
  },

  /** Festschreiben im Browser - die Kopie, die `app.html` vor dem Zeichnen liest. */
  persist: (value: Accent) => {
    if (!browser) return;
    try {
      localStorage.setItem(STORAGE_KEY, value);
    } catch {
      /* Privates Fenster: dann gilt es eben nur für diese Sitzung. */
    }
  },

  /** Falls das Inline-Skript in `app.html` nicht gelaufen ist. */
  initialize: () => {
    const value = stored();
    store.set(value);
    paint(value);
  }
};
