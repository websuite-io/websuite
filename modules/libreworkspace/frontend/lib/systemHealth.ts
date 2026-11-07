import type { DiskState, HistoryPoint, SystemData } from './healthApi';

/**
 * Was die Abschnitte Verlauf, Platten, Updates, Dienste und Timer rechnen (Server 0.1.5), ohne
 * Svelte - darum mit Tests (`systemHealth.test.ts`). Farben nur über Tokens.
 */

export const DISK_DOT: Record<DiskState | 'warning' | 'failed' | 'ok', string> = {
  ok: 'bg-success',
  warning: 'bg-warning',
  failed: 'bg-destructive',
  unknown: 'bg-muted-foreground/40'
};

export const DISK_LABEL: Record<DiskState, string> = {
  ok: 'libreworkspace.gesundheit.disk.ok',
  warning: 'libreworkspace.gesundheit.disk.warning',
  failed: 'libreworkspace.gesundheit.disk.failed',
  unknown: 'libreworkspace.health.unknown'
};

export function diskDot(state: string): string {
  return DISK_DOT[state as DiskState] ?? DISK_DOT.unknown;
}

export function diskLabel(state: string): string {
  return DISK_LABEL[state as DiskState] ?? DISK_LABEL.unknown;
}

/** Das Schlimmste der Platten, Felder und Volumes - für den Punkt am Abschnitt. */
export function worstStorage(data: SystemData): DiskState {
  const states = [
    ...data.smart.disks.map((d) => d.state),
    ...data.raid.arrays.map((a) => a.health),
    ...data.lvm.volumes.map((v) => v.health)
  ];
  if (states.includes('failed')) return 'failed';
  if (states.includes('warning')) return 'warning';
  if (states.includes('ok')) return 'ok';
  return 'unknown';
}

/** Auffällige Platten, Felder und Volumes - für das Widget „Platten“, die schlimmsten zuerst. */
export type StorageProblem = { name: string; state: 'warning' | 'failed'; detail: string; problems: Record<string, number> };

export function storageProblems(data: SystemData): StorageProblem[] {
  const found: StorageProblem[] = [];
  for (const d of data.smart.disks) {
    if (d.state === 'warning' || d.state === 'failed') {
      found.push({ name: d.device, state: d.state, detail: d.model, problems: d.problems });
    }
  }
  for (const a of data.raid.arrays) {
    if (a.health === 'warning' || a.health === 'failed') found.push({ name: a.name, state: a.health, detail: `RAID [${a.status}]${a.sync ? ` ${a.sync}` : ''}`, problems: {} });
  }
  for (const v of data.lvm.volumes) {
    if (v.health === 'warning' || v.health === 'failed') found.push({ name: `${v.group}/${v.name}`, state: v.health, detail: 'LVM', problems: {} });
  }
  return found.sort((a, b) => (a.state === b.state ? 0 : a.state === 'failed' ? -1 : 1));
}

/** Gibt es überhaupt etwas über die Platten zu sagen? */
export function hasStorage(data: SystemData): boolean {
  return data.smart.available || data.raid.arrays.length > 0 || data.lvm.volumes.length > 0;
}

/** Ein Zeitpunkt der Achse: im Stundenverlauf die Uhrzeit, sonst Tag und Uhrzeit. */
export function axisLabel(iso: string, range: string, locale: string): string {
  const date = new Date(iso);
  if (range === '7d') return date.toLocaleString(locale, { weekday: 'short', hour: '2-digit', hourCycle: 'h23' });
  return date.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
}

export type HistoryMetric = 'cpu' | 'mem' | 'load' | 'disk' | 'net';

/** Die Punkte einer Kurve - Lücken bleiben `null`, die erste Zeile ohne Raten fällt weg. */
export type SeriesRow = { t: string; a: number | null; b?: number | null };

export function seriesFor(points: HistoryPoint[], metric: HistoryMetric): SeriesRow[] {
  return points
    .map((p): SeriesRow => {
      switch (metric) {
        case 'disk':
          return { t: p.t, a: p.disk_read, b: p.disk_write };
        case 'net':
          return { t: p.t, a: p.net_in, b: p.net_out };
        default:
          return { t: p.t, a: p[metric] };
      }
    })
    .filter((row) => row.a != null || row.b != null);
}

/** Bytes je Sekunde lesbar: 1,2 MB/s. */
export function formatRate(value: number | null | undefined, locale: string): string {
  if (value == null) return '–';
  const units = ['B/s', 'KB/s', 'MB/s', 'GB/s'];
  let n = value;
  let i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i++;
  }
  return `${n.toLocaleString(locale, { maximumFractionDigits: n < 10 ? 1 : 0 })} ${units[i]}`;
}

/** „vor 3 h“ / „in 20 min“ - für Timer. */
export function relative(iso: string | null, now: number, locale: string): string {
  if (!iso) return '–';
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto', style: 'short' });
  const abs = Math.abs(seconds);
  if (abs < 90) return rtf.format(Math.round(seconds), 'second');
  if (abs < 90 * 60) return rtf.format(Math.round(seconds / 60), 'minute');
  if (abs < 36 * 3600) return rtf.format(Math.round(seconds / 3600), 'hour');
  return rtf.format(Math.round(seconds / 86400), 'day');
}
