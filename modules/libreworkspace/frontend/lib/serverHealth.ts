import type { Check, HealthApp, HealthPart, PartState } from './healthApi';

/**
 * Was die Seite „Gesundheit“ rechnet, ohne Svelte - darum mit Tests (`serverHealth.test.ts`).
 * Farben nur über Tokens (`success`, `warning`, `destructive`).
 */

export type Tone = 'ok' | 'warn' | 'critical' | 'none';

/** Ab `warn` gelb, ab `critical` rot (Voreinstellung 85 / 95 %). */
export function usageTone(percent: number | null | undefined, warn = 85, critical = 95): Tone {
  if (percent == null || Number.isNaN(percent)) return 'none';
  if (percent >= critical) return 'critical';
  if (percent >= warn) return 'warn';
  return 'ok';
}

export const TONE_DOT: Record<Tone, string> = {
  ok: 'bg-success',
  warn: 'bg-warning',
  critical: 'bg-destructive',
  none: 'bg-muted-foreground/40'
};

/** Für `Progress`: die Füllung in der Farbe der Schwelle. */
export const TONE_BAR: Record<Tone, string> = {
  ok: '',
  warn: '[&>*]:bg-warning',
  critical: '[&>*]:bg-destructive',
  none: ''
};

export const PART_DOT: Record<PartState, string> = {
  up: 'bg-success',
  trouble: 'bg-warning',
  down: 'bg-destructive'
};

export const PART_LABEL: Record<PartState, string> = {
  up: 'libreworkspace.gesundheit.part.up',
  trouble: 'libreworkspace.gesundheit.part.trouble',
  down: 'libreworkspace.gesundheit.part.down'
};

export function partDot(state: string): string {
  return PART_DOT[state as PartState] ?? 'bg-muted-foreground/40';
}

export function partLabel(state: string): string {
  return PART_LABEL[state as PartState] ?? 'libreworkspace.health.unknown';
}

export function checkDot(check: Pick<Check, 'ok'>): string {
  return check.ok === true ? 'bg-success' : check.ok === false ? 'bg-destructive' : 'bg-muted-foreground/40';
}

/** Teile, die nicht laufen - für das Widget und die Kopfzeile einer App. */
export function badParts(app: Pick<HealthApp, 'parts'>): HealthPart[] {
  return app.parts.filter((p) => p.state !== 'up');
}

/** Rote und gelbe Apps zuerst, dann nach Namen. */
export function sortApps<T extends Pick<HealthApp, 'health' | 'name'>>(apps: T[]): T[] {
  const rank: Record<string, number> = { failed: 0, degraded: 1, stopped: 2, unknown: 3, running: 4 };
  return [...apps].sort((a, b) => (rank[a.health] ?? 3) - (rank[b.health] ?? 3) || a.name.localeCompare(b.name));
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes == null) return '–';
  const gib = bytes / 1024 ** 3;
  if (gib >= 1000) return `${(gib / 1024).toFixed(1)} TiB`;
  if (gib >= 10) return `${Math.round(gib)} GiB`;
  if (gib >= 1) return `${gib.toFixed(1)} GiB`;
  return `${Math.round(bytes / 1024 ** 2)} MiB`;
}

export function formatMb(mb: number | null | undefined): string {
  return mb == null ? '–' : formatBytes(mb * 1024 ** 2);
}

/** Dauer kurz: „45 s“, „12 min“, „3 h 5 min“, „2 d 4 h“. */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '–';
  const s = Math.max(0, Math.round(seconds));
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (d) return h ? `${d} d ${h} h` : `${d} d`;
  if (h) return m ? `${h} h ${m} min` : `${h} h`;
  if (m) return `${m} min`;
  return `${s} s`;
}

/** Sekunden seit einer ISO-Zeit - für „läuft seit“. */
export function secondsSince(iso: string | null | undefined, now = Date.now()): number | null {
  if (!iso) return null;
  const at = Date.parse(iso);
  return Number.isNaN(at) ? null : Math.max(0, (now - at) / 1000);
}

/** Verfügbarkeit: 100 % ganz, sonst mit bis zu drei Stellen, ohne Nullen am Ende. */
export function formatAvailability(value: number): string {
  if (value >= 100) return '100 %';
  return `${Number(value.toFixed(value >= 99 ? 3 : 2))} %`;
}

export function availabilityTone(value: number): Tone {
  if (value >= 99.9) return 'ok';
  if (value >= 99) return 'warn';
  return 'critical';
}

/** Ist die Last hoch? Gemessen an den Kernen: ab 1 je Kern gelb, ab 2 rot. */
export function loadTone(load: number, cores: number): Tone {
  const perCore = load / Math.max(1, cores);
  return perCore >= 2 ? 'critical' : perCore >= 1 ? 'warn' : 'ok';
}
