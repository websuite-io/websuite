import type { ManagedWindow, Rect } from '#core/shell/windows.ts';
import type { Snapped } from './snapState.svelte';
import type { LayoutId } from './snap';

/**
 * Fenster je Konto (Desktop 0.4) - was zum Server geht und was von dort zurückkommt.
 * Gegenstück: `modules/desktop/backend/windows_api.py`, dessen Regeln hier gespiegelt sind:
 * was der Server ablehnen würde, geht gar nicht erst hin, sonst scheiterte das ganze Speichern
 * an einem Fenster.
 */

export const MAX_WINDOWS = 30;
const LAYOUTS: readonly LayoutId[] = ['halves', 'twoThirdsLeft', 'twoThirdsRight', 'thirds', 'quadrants'];

export interface StoredState {
  windows: ManagedWindow[];
  snapped: Record<string, Snapped>;
}

/** Was der Server liefert: `windows` ist `null`, solange das Konto nie gespeichert hat. */
export interface ServerState {
  windows: unknown[] | null;
  snapped: unknown;
  shortcuts: boolean;
  saved_at: string | null;
}

function appPath(value: unknown): boolean {
  return typeof value === 'string' && value.startsWith('/') && !value.startsWith('//') && !value.includes('\\') && value.length <= 2000;
}

function webUrl(value: unknown): boolean {
  return typeof value === 'string' && /^https?:\/\//i.test(value) && value.length <= 2000;
}

function plain(value: unknown): boolean {
  return typeof value === 'boolean' || (typeof value === 'number' && Number.isFinite(value)) || (typeof value === 'string' && value.length <= 2000);
}

/** Ob der Server dieses Fenster nimmt. */
export function storable(win: ManagedWindow): boolean {
  const params = win.params ?? {};
  const entries = Object.entries(params);
  if (entries.length > 10 || !entries.every(([k, v]) => k.length > 0 && k.length <= 40 && plain(v))) return false;
  if ('href' in params && !appPath(params.href)) return false;
  if ('url' in params && !webUrl(params.url)) return false;
  return win.id.length > 0 && win.id.length <= 300 && win.kind.length <= 64 && win.title.length <= 200;
}

function isRect(value: unknown): value is Rect {
  if (!value || typeof value !== 'object') return false;
  const r = value as Record<string, unknown>;
  return ['x', 'y', 'width', 'height'].every((k) => typeof r[k] === 'number' && Number.isFinite(r[k]));
}

function rect(r: Rect): Rect {
  return { x: r.x, y: r.y, width: r.width, height: r.height };
}

/** Angedockt nur, was zu einem offenen Fenster gehört und ein bekanntes Layout ist. */
export function restoreSnapped(raw: unknown, ids: ReadonlySet<string>): Record<string, Snapped> {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
  const out: Record<string, Snapped> = {};
  for (const [id, item] of Object.entries(raw as Record<string, unknown>)) {
    if (!ids.has(id) || !item || typeof item !== 'object') continue;
    const { zone, restore } = item as { zone?: { layout?: unknown; zone?: unknown }; restore?: unknown };
    if (!zone || !LAYOUTS.includes(zone.layout as LayoutId) || !isRect(restore)) continue;
    if (typeof zone.zone !== 'number' || !Number.isInteger(zone.zone) || zone.zone < 0 || zone.zone > 3) continue;
    out[id] = { zone: { layout: zone.layout as LayoutId, zone: zone.zone }, restore: rect(restore) };
  }
  return out;
}

/** Der Rumpf zum Speichern - nur, was der Server nimmt, höchstens {@link MAX_WINDOWS} Fenster. */
export function toStored(windows: readonly ManagedWindow[], snapped: Record<string, Snapped>): StoredState {
  const kept = windows.filter(storable).slice(-MAX_WINDOWS);
  const ids = new Set(kept.map((w) => w.id));
  return {
    windows: kept.map((w) => ({
      id: w.id,
      kind: w.kind,
      title: w.title,
      ...(w.icon ? { icon: w.icon } : {}),
      params: { ...w.params },
      state: w.state,
      z: w.z,
      x: w.x,
      y: w.y,
      width: w.width,
      height: w.height,
      restore: w.restore ? rect(w.restore) : null
    })),
    snapped: restoreSnapped(snapped, ids)
  };
}

/**
 * Speichert erst, wenn eine Weile nichts mehr passiert - beim Ziehen ändert sich die Lage
 * sechzigmal je Sekunde. Gleiches wird nicht zweimal geschickt.
 */
export class Saver {
  private timer: ReturnType<typeof setTimeout> | undefined;
  private pending: string | null = null;
  private last: string | null = null;

  constructor(
    private readonly send: (body: string, keepalive: boolean) => Promise<boolean>,
    private readonly delay = 800
  ) {}

  /** Der Stand, der zuletzt geladen oder gespeichert wurde - Gleiches geht nicht noch einmal hin. */
  known(body: string): void {
    this.last = body;
  }

  schedule(body: string): void {
    if (body === this.last && this.pending === null) return;
    this.pending = body;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.flush(false), this.delay);
  }

  /** Sofort schicken - beim Verlassen der Seite mit `keepalive`. */
  async flush(keepalive = false): Promise<void> {
    clearTimeout(this.timer);
    const body = this.pending;
    this.pending = null;
    if (body === null || body === this.last) return;
    if (await this.send(body, keepalive)) this.last = body;
  }

  cancel(): void {
    clearTimeout(this.timer);
    this.pending = null;
  }
}
