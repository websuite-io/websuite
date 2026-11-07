import { browser } from '$app/env';
import { parseOklch, type Oklch } from '#core/design/color.ts';
import {
  emptyTheme,
  normalizeTheme,
  themeToCss,
  type DesignTheme
} from '#core/design/designTokens.ts';

/**
 * Das Design, wie es im Dokument ankommt und wie es zwischen Besuchen bleibt.
 *
 * Gesetzt wird über ein eingehängtes `<style>`, nicht über `style.setProperty`
 * auf `<html>`: ein Inline-Stil kennt den Unterschied zwischen hell und dunkel
 * nicht und würde beide Helligkeiten mit demselben Wert überschreiben. Ein
 * Stylesheet kann `:root` und `.dark` getrennt bedienen, so wie `app.css` es
 * auch tut.
 *
 * Alles Rechenbare - der Katalog, die Ableitung der Farbfamilien, das
 * Erzeugen des Stylesheets - steht in `core/frontend/design/designTokens.ts`.
 */

export * from '#core/design/designTokens.ts';

import { THEME_STYLE_ID } from '#core/design/designTokens.ts';
export { THEME_STYLE_ID } from '#core/design/designTokens.ts';

/**
 * Drei Ebenen, nicht zwei.
 *
 * | Ebene       | Wo                              | Wofür                      |
 * |-------------|---------------------------------|----------------------------|
 * | Vorschau    | `<style id="modulstack-design">`  | was man **jetzt** sieht    |
 * | Vorab-Kopie | `localStorage['design-theme']`  | kein Aufblitzen beim Laden |
 * | Wahrheit    | `user_settings.theme`           | was **gilt**               |
 *
 * Damit lösen sich zwei Dinge auf, die sich scheinbar widersprachen: explizites
 * Speichern, und ein Design-Editor, der sofort zeigt, was man einstellt.
 *
 * `design-theme` **spiegelt** jetzt den Server, statt mit ihm zu konkurrieren.
 * Es wird nur beim Speichern geschrieben. Ein Entwurf liegt daneben, unter
 * `design-theme-draft`, und `app.html` liest ihn nie - ein liegengelassener
 * Entwurf wird deshalb nie gezeichnet, es blitzt nichts auf.
 */
export const THEME_STORAGE_KEY = 'design-theme';

/**
 * Der Arbeitsstand der Einstellungsseite.
 *
 * Getrennt vom Spiegel, damit „Tab zugemacht mitten im Bearbeiten" wiederholbar
 * ist statt still verloren: beim Betreten der Seite wird ein vorhandener Entwurf
 * wiederhergestellt, der Abschnitt startet als „geändert", und die Seite sagt
 * das auch.
 */
export const THEME_DRAFT_KEY = 'design-theme-draft';
/** Damit man auch aus einem selbst zerschossenen Design wieder herausfindet. */
export const BYPASS_PARAM = 'design';

/** Was gerade gilt - der eigene Wert, sonst der aus `app.css`. */
export function readToken(token: string): Oklch | null {
  if (!browser) return null;
  const raw = getComputedStyle(document.documentElement).getPropertyValue(`--${token}`);
  return parseOklch(raw);
}

/* -------------------------------------------------------------- Anwenden --- */

/**
 * Das Stylesheet des Themes, immer als letztes im Kopf.
 *
 * Die Überschreibungen haben dieselbe Spezifität wie die Vorgaben in
 * `app.css` (`:root` gegen `:root`), es entscheidet also die Reihenfolge. Im
 * fertigen Bau steht `app.css` als `<link>` schon da, wenn das Inline-Skript
 * läuft - im Entwicklungsmodus hängt Vite seine Stile dagegen erst zur
 * Laufzeit ein und käme danach. Deshalb wird bei jedem Anwenden ans Ende
 * gerückt: `append` verschiebt ein vorhandenes Element, statt es zu doppeln.
 */
function styleElement(): HTMLStyleElement | null {
  if (!browser) return null;
  let element = document.getElementById(THEME_STYLE_ID) as HTMLStyleElement | null;
  if (!element) {
    element = document.createElement('style');
    element.id = THEME_STYLE_ID;
  }
  if (element !== document.head.lastElementChild) document.head.append(element);
  return element;
}

/** True, wenn die Adresse `?design=aus` trägt - der Weg zurück. */
export function bypassed(): boolean {
  if (!browser) return false;
  return new URLSearchParams(location.search).get(BYPASS_PARAM) === 'aus';
}

function readKey(key: string): DesignTheme | null {
  if (!browser) return null;
  try {
    const raw = localStorage.getItem(key);
    return raw ? normalizeTheme(JSON.parse(raw)) : null;
  } catch {
    return null;
  }
}

function writeKey(key: string, theme: DesignTheme) {
  if (!browser) return;
  try {
    localStorage.setItem(key, JSON.stringify(theme));
  } catch {
    /* Privates Fenster: dann gilt es eben nur für diese Sitzung. */
  }
}

function removeKey(key: string) {
  if (!browser) return;
  try {
    localStorage.removeItem(key);
  } catch {
    /* Nichts zu tun - es war ohnehin nicht zu speichern. */
  }
}

/** Der Entwurf, der vom letzten Besuch liegengeblieben ist - oder nichts. */
export function readThemeDraft(): DesignTheme | null {
  return readKey(THEME_DRAFT_KEY);
}

export function clearThemeDraft() {
  removeKey(THEME_DRAFT_KEY);
}

/**
 * Festschreiben: der Spiegel bekommt den neuen Stand, der Entwurf fällt weg.
 *
 * Wird nach einem erfolgreichen Sichern am Server gerufen - nicht davor. Der
 * Spiegel soll den Server spiegeln, auch wenn das Sichern fehlschlägt.
 */
export function commitTheme(theme: DesignTheme) {
  writeKey(THEME_STORAGE_KEY, theme);
  clearThemeDraft();
  designTheme.value = theme;
}

export const designTheme = $state<{ value: DesignTheme; loaded: boolean }>({
  value: emptyTheme(),
  loaded: false
});

export function applyTheme(theme: DesignTheme) {
  const element = styleElement();
  if (!element) return;
  element.textContent = bypassed() ? '' : themeToCss(theme);
}

/**
 * Eine Änderung aus dem Editor: sofort auf dem Schirm, und als Entwurf gemerkt.
 *
 * Geht nach `design-theme-draft`, **nicht** nach `design-theme`. Der Unterschied
 * ist die ganze Regel, die auch so in der Oberfläche steht:
 *
 * > Darstellung wirkt sofort auf dem Schirm, wird aber erst beim Speichern
 * > festgeschrieben.
 */
export function setTheme(theme: DesignTheme) {
  designTheme.value = theme;
  if (!browser) return;
  writeKey(THEME_DRAFT_KEY, theme);
  applyTheme(theme);
}

/**
 * Beim Start festlegen, welches Design gilt. **Der Server gewinnt immer.**
 *
 * Vorher stand hier eine Abwägung: der Browser sei der Arbeitsstand, der Server
 * der gesicherte, also gewinne das Lokale - sonst verschwänden ungesicherte
 * Änderungen beim Neuladen. Daran scheiterte aber genau ein Fall: „ein geleertes
 * Design auf andere Geräte bringen". Ein `{}` vom Server durfte nichts
 * überschreiben, weil es „nie gesichert" *oder* „bewusst leer" heissen konnte -
 * und Djangos JSON-Feld hat für den Unterschied keinen Zustand.
 *
 * Seit der Arbeitsstand unter `design-theme-draft` eigenständig daneben liegt,
 * fällt die Abwägung weg: `design-theme` ist nur noch ein Spiegel des Servers,
 * und ein Spiegel widerspricht nicht. (Für „nie gesichert" gegen „bewusst leer"
 * gibt es jetzt `user_settings.theme_saved_at`.)
 *
 * Ohne Argument - beim ersten Lauf, bevor der Server geantwortet hat - wird nur
 * angewendet, was im Browser liegt. Das steht ohnehin schon auf dem Schirm, das
 * Inline-Skript in `app.html` hat es gezeichnet.
 */
export function initTheme(remote?: DesignTheme | null) {
  const fromServer = remote !== undefined;
  const theme = fromServer
    ? normalizeTheme(remote ?? {})
    : (readKey(THEME_STORAGE_KEY) ?? emptyTheme());

  designTheme.value = theme;
  designTheme.loaded = true;
  if (fromServer) writeKey(THEME_STORAGE_KEY, theme);
  applyTheme(theme);
}
