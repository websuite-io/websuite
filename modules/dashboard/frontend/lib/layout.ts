import {
  clampSize,
  WIDGET_SIZES,
  type GridSize,
  type RegisteredWidget,
  type WidgetMove,
  type WidgetSizeName
} from '#core/shell/widgets.ts';

/**
 * Die Anordnung eines Dashboards - rein, ohne Runes, damit sie prüfbar bleibt.
 *
 * Ein Konto hat mehrere Seiten (`boards`), jede eine Liste von Widgets. Die
 * **Reihenfolge der Liste ist die Anordnung**: das Raster füllt Zeile für Zeile
 * und rückt nach (`grid-auto-flow: dense`). Freie Koordinaten gibt es bewusst
 * nicht - sie brauchten Kollisionsregeln, liessen Lücken stehen und wären am
 * Handy mit einer Spalte ohnehin bedeutungslos.
 *
 * Gespeichert wird das Ganze je Konto als Einstellungen des Moduls `dashboard`.
 */

export interface Placement {
  /** Dieses Exemplar - ein Widget-Typ kann mehrmals auf einer Seite stehen. */
  id: string;
  type: string;
  w: number;
  h: number;
  config?: Record<string, unknown>;
}

export interface Board {
  id: string;
  name: string;
  widgets: Placement[];
}

export interface DashboardState {
  version: 1;
  active: string;
  boards: Board[];
}

export function newId(prefix = 'w'): string {
  return `${prefix}-${Math.random().toString(36).slice(2, 10)}`;
}

/** Ein Exemplar eines Widgets in seiner Vorgabegrösse. */
export function place(widget: RegisteredWidget, size?: WidgetSizeName): Placement {
  const preset = WIDGET_SIZES[size ?? widget.sizes[0] ?? 'm'];
  return { id: newId(), type: widget.type, ...clampSize(preset, widget) };
}

/** Welche Grösse eine Platzierung gerade hat - für die Markierung im Menü. */
export function sizeName(p: GridSize): WidgetSizeName | null {
  for (const [name, s] of Object.entries(WIDGET_SIZES)) {
    if (s.w === p.w && s.h === p.h) return name as WidgetSizeName;
  }
  return null;
}

// --- Veränderungen: jede gibt eine neue Seite zurück -------------------------

export function addWidget(board: Board, placement: Placement): Board {
  return { ...board, widgets: [...board.widgets, placement] };
}

export function removeWidget(board: Board, id: string): Board {
  return { ...board, widgets: board.widgets.filter((w) => w.id !== id) };
}

/** Ein Widget an die Stelle `to` schieben (Index in der Liste nach dem Entfernen). */
export function moveWidget(board: Board, id: string, to: number): Board {
  const from = board.widgets.findIndex((w) => w.id === id);
  if (from < 0) return board;
  const list = [...board.widgets];
  const [item] = list.splice(from, 1);
  list.splice(Math.max(0, Math.min(list.length, to)), 0, item);
  return { ...board, widgets: list };
}

/** Um `delta` Plätze nach vorn (negativ) oder hinten - für die Pfeiltasten. */
export function shiftWidget(board: Board, id: string, delta: number): Board {
  const from = board.widgets.findIndex((w) => w.id === id);
  return from < 0 ? board : moveWidget(board, id, from + delta);
}

export function resizeWidget(
  board: Board,
  id: string,
  size: GridSize,
  widget?: RegisteredWidget
): Board {
  return {
    ...board,
    widgets: board.widgets.map((w) => (w.id === id ? { ...w, ...clampSize(size, widget) } : w))
  };
}

export function configureWidget(board: Board, id: string, config: Record<string, unknown>): Board {
  return { ...board, widgets: board.widgets.map((w) => (w.id === id ? { ...w, config } : w)) };
}

export function replaceBoard(state: DashboardState, board: Board): DashboardState {
  return { ...state, boards: state.boards.map((b) => (b.id === board.id ? board : b)) };
}

// --- Vorlagen ----------------------------------------------------------------

/**
 * Die Vorlagen für eine neue Seite. Gebaut aus dem, was angemeldet **und**
 * für dieses Konto sichtbar ist - eine Vorlage nennt Widget-Typen, und fehlt
 * einer (Modul nicht installiert, kein Administrator), fällt er einfach weg.
 */
/** Eine Grösse in der Vorlage: eine der drei Stufen oder genau in Rasterzellen. */
type PresetSize = WidgetSizeName | GridSize;

/** `name` ist die Vorgabe ohne Übersetzung (erste Seite beim Anlegen); die Oberfläche nimmt `nameKey`. */
export const PRESETS: {
  id: string;
  name: string;
  nameKey: string;
  descriptionKey: string;
  types: [string, PresetSize?][];
}[] = [
  {
    id: 'uebersicht',
    name: 'Dashboard',
    nameKey: 'dashboard.preset.uebersicht',
    descriptionKey: 'dashboard.preset.uebersicht.hint',
    types: [
      ['dashboard.app*', 's'],
      ['scripts.due', 's'],
      ['crm.leads', 's'],
      ['dashboard.system.services', 's'],
      ['dashboard.clock', 's'],
      ['dashboard.system.server', 'm']
    ]
  },
  {
    id: 'betrieb',
    name: 'Betrieb',
    nameKey: 'dashboard.preset.betrieb',
    descriptionKey: 'dashboard.preset.betrieb.hint',
    types: [
      ['dashboard.system.server', 'm'],
      ['dashboard.system.services', 'm'],
      ['dashboard.web.monitor', 'm'],
      ['dashboard.actions', 'm']
    ]
  },
  {
    id: 'kennzahlen',
    name: 'Kennzahlen',
    nameKey: 'dashboard.preset.kennzahlen',
    descriptionKey: 'dashboard.preset.kennzahlen.hint',
    // Echte Zahlen aus den Modulen (Dashboard 0.4) - die Beispiel-Widgets (`dashboard.beispiele`)
    // stehen in keiner Vorlage mehr; wer sie will, fügt sie selbst hinzu.
    types: [
      ['crm.leads', 's'],
      ['scripts.due', 's'],
      ['kpi.insight', 'l'],
      ['dashboard.tasks', 'm']
    ]
  },
  { id: 'leer', name: 'Leer', nameKey: 'dashboard.preset.leer', descriptionKey: 'dashboard.preset.leer.hint', types: [] }
];

export function boardFromPreset(
  presetId: string,
  available: RegisteredWidget[],
  name?: string
): Board {
  const preset = PRESETS.find((p) => p.id === presetId) ?? PRESETS[PRESETS.length - 1];
  const byType = new Map(available.map((w) => [w.type, w]));
  const widgets: Placement[] = [];
  for (const [type, size] of preset.types) {
    // `typ*`: eine Kachel je Variante - etwa je eingeschalteter App.
    if (type.endsWith('*')) {
      const widget = byType.get(type.slice(0, -1));
      for (const variant of widget?.variants?.() ?? []) {
        const p = typeof size === 'object' ? { ...place(widget!), ...clampSize(size, widget) } : place(widget!, size);
        widgets.push({ ...p, config: { ...variant.config } });
      }
      continue;
    }
    const widget = byType.get(type);
    if (!widget) continue;
    const p =
      typeof size === 'object' ? { ...place(widget), ...clampSize(size, widget) } : place(widget, size);
    widgets.push(p);
  }
  return { id: newId('b'), name: name ?? preset.name, widgets };
}

export function initialState(available: RegisteredWidget[]): DashboardState {
  const board = boardFromPreset('uebersicht', available);
  return { version: 1, active: board.id, boards: [board] };
}

/**
 * Was gespeichert war, auf Form prüfen. Ein kaputter Eintrag soll das Dashboard
 * nicht leeren - er fällt weg, der Rest bleibt. Unbekannte Widget-Typen bleiben
 * stehen (das Modul ist vielleicht nur abgeschaltet); der Rahmen zeigt sie als
 * „nicht verfügbar“. Ein Widget, das umgezogen ist (`moves`), steht danach unter seinem
 * neuen Typ - gespeichert wird das mit der nächsten Änderung.
 */
export function parseState(raw: unknown, available: RegisteredWidget[], moves: WidgetMove[] = []): DashboardState {
  const moved = new Map(moves.map((m) => [m.from, m]));
  const data = raw as Partial<DashboardState> | null;
  if (!data || !Array.isArray(data.boards) || data.boards.length === 0) return initialState(available);
  const boards: Board[] = data.boards
    .filter((b): b is Board => !!b && typeof b.id === 'string' && Array.isArray(b.widgets))
    .map((b) => ({
      id: b.id,
      name: typeof b.name === 'string' && b.name.trim() ? b.name : 'Seite',
      widgets: b.widgets
        .filter((w) => w && typeof w.id === 'string' && typeof w.type === 'string')
        .map((w) => {
          const config = w.config && typeof w.config === 'object' ? w.config : undefined;
          const move = moved.get(w.type);
          const next = move?.config ? move.config(config ?? {}) : config;
          return {
            id: w.id,
            type: move?.to ?? w.type,
            ...clampSize({ w: Number(w.w) || 3, h: Number(w.h) || 2 }),
            ...(next ? { config: next } : {})
          };
        })
    }));
  if (boards.length === 0) return initialState(available);
  const active = boards.some((b) => b.id === data.active) ? (data.active as string) : boards[0].id;
  return { version: 1, active, boards };
}

// --- Raster je Bildschirmbreite (Dashboard 1.0, Handy) -------------------------

/**
 * Die Spannen einer Platzierung im Raster mit 12, 6 und 2 Spalten - CSS rechnet nicht zuverlässig mit
 * `round()`. Am Handy (2 Spalten) stehen kleine Widgets (bis 3 von 12) zu zweit, alles andere über die
 * ganze Breite.
 */
export function gridSpans(p: GridSize): { w12: number; w6: number; w2: number; h: number } {
  return { w12: p.w, w6: Math.max(2, Math.min(6, Math.round(p.w / 2))), w2: p.w <= 3 ? 1 : 2, h: p.h };
}

/**
 * Die neue Breite (in Zwölfteln) nach dem Ziehen an der Ecke um `delta` Spalten eines Rasters mit
 * `columns` Spalten. Am Handy gibt es nur halb und ganz: aus halb wird ganz mit der Breite eines
 * mittleren Widgets (6) - oder der alten, wenn sie schon breiter war -, aus ganz wird halb (3). So
 * ändert ein Handgriff am Handy die Anordnung am Rechner nicht mehr als nötig.
 */
export function resizedWidth(startW: number, delta: number, columns: number): number {
  if (columns <= 2) {
    const half = startW <= 3;
    const cols = Math.max(1, Math.min(2, (half ? 1 : 2) + delta));
    if (cols === 1) return half ? startW : 3;
    return half ? 6 : startW;
  }
  return startW + delta * (12 / columns);
}

/**
 * Wie weit die Seite beim Ziehen von selbst rollt: nahe am oberen oder unteren Rand (`zone` px) umso
 * schneller, je näher - am Handy erreicht man so jede Stelle einer langen Seite, ohne loszulassen.
 * Negativ: nach oben.
 */
export function edgeScroll(y: number, height: number, zone = 72, max = 18): number {
  if (height <= 0) return 0;
  if (y < zone) return -Math.ceil(max * Math.min(1, (zone - y) / zone));
  if (y > height - zone) return Math.ceil(max * Math.min(1, (y - (height - zone)) / zone));
  return 0;
}
