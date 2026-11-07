import editorWorker from 'monaco-editor/editor/editor.worker.js?worker';
import cssWorker from 'monaco-editor/languages/features/css/css.worker.js?worker';
import * as monaco from 'monaco-editor/editor';
import 'monaco-editor/languages/definitions/css/register';
import 'monaco-editor/languages/features/css/register';
// Die Beiträge des Editors (CodeLens, Faltung, Farbwähler …) und ihre Dienste gleich mit laden.
// Sonst holt sie erst der CSS-Teil nach (`cssMode` → `workerManager` → `internal/common/workers`),
// wenn der erste Editor seine Dienste schon eingerichtet hat - und der nächste Editor (etwa nach
// Zurück in den Einstellungen) bricht mit „CodeLensContribution depends on UNKNOWN service
// ICodeLensCache“ ab.
import 'monaco-editor/internal/common/workers';

/**
 * Der Editor-Core von VS Code, auf CSS zugeschnitten.
 *
 * Diese Datei wird ausschließlich nachgeladen - `CssEditor.svelte` holt sie
 * per `await import()` und erst, wenn jemand den Editor aufklappt. Ein fester
 * Import würde sie in das Bündel der Einstellungsseite ziehen, und die ist
 * heute knapp zwanzig Kilobyte groß; Monaco ist ein Vielfaches davon. Er
 * fasst außerdem beim Laden das DOM an, also bräche ein fester Import das
 * serverseitige Rendern mit `window is not defined`.
 *
 * Zu den Pfaden: seit Version 0.56 bildet die Export-Map `./*` selbst schon
 * auf `esm/vs/*` ab. Ein `monaco-editor/esm/vs/editor/editor.worker.js`, wie
 * es in fast jeder Anleitung steht, löst deshalb auf `esm/vs/esm/vs/…` auf -
 * der Entwicklungsserver verzeiht das, der Produktionsbau bricht daran ab.
 * Die Endung `.js` gehört aus demselben Grund dazu.
 */

export type Monaco = typeof monaco;

let configured = false;

/** Die Farben aus `app.css`, wie sie gerade gelten. */
function token(name: string): string {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();
  return raw ? `hsl(${raw})` : '';
}

/**
 * Monaco kann keine CSS-Variablen lesen - `defineTheme` will feste Werte.
 * Also werden sie hier abgelesen und bei jedem Wechsel neu gesetzt. In einem
 * Design-Editor fällt sofort auf, wenn ausgerechnet er im alten Design
 * stehenbleibt.
 */
function toHex(name: string, fallback: string): string {
  const value = token(name);
  if (!value) return fallback;
  const probe = document.createElement('canvas').getContext('2d');
  if (!probe) return fallback;
  probe.fillStyle = value;
  return probe.fillStyle.startsWith('#') ? probe.fillStyle : fallback;
}

export const THEME_NAME = 'modulstack';

export function applyEditorTheme(dark: boolean) {
  monaco.editor.defineTheme(THEME_NAME, {
    base: dark ? 'vs-dark' : 'vs',
    inherit: true,
    rules: [],
    colors: {
      'editor.background': toHex('card', dark ? '#1f1d1b' : '#ffffff'),
      'editor.foreground': toHex('foreground', dark ? '#fafaf9' : '#1c1917'),
      'editorLineNumber.foreground': toHex('muted-foreground', '#78716c'),
      'editorLineNumber.activeForeground': toHex('foreground', '#1c1917'),
      'editorCursor.foreground': toHex('primary', '#f97316'),
      'editor.lineHighlightBorder': toHex('border', '#e7e5e4'),
      'editorWidget.background': toHex('popover', dark ? '#1f1d1b' : '#ffffff'),
      'editorWidget.border': toHex('border', '#e7e5e4'),
      'editorSuggestWidget.background': toHex('popover', dark ? '#1f1d1b' : '#ffffff'),
      'editorSuggestWidget.border': toHex('border', '#e7e5e4'),
      'editorSuggestWidget.selectedBackground': toHex('accent', dark ? '#332f2c' : '#f5f5f4')
    }
  });
  monaco.editor.setTheme(THEME_NAME);
}

/**
 * Nur einmal einrichten, auch wenn zwei Aufrufe gleichzeitig kommen - der
 * zweite bekäme sonst einen halb aufgebauten Editor.
 */
export function loadMonaco(): Monaco {
  if (!configured) {
    self.MonacoEnvironment = {
      getWorker(_id: string, label: string) {
        return label === 'css' || label === 'scss' || label === 'less'
          ? new cssWorker()
          : new editorWorker();
      }
    };
    configured = true;
  }
  return monaco;
}
