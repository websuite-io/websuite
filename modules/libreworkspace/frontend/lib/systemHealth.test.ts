import { describe, expect, it } from 'vitest';
import type { HistoryPoint, SystemData } from './healthApi';
import { diskDot, formatRate, hasStorage, relative, seriesFor, storageProblems, worstStorage } from './systemHealth';

const empty: SystemData = {
  checked_at: '2026-10-30T10:00:00Z',
  smart: { available: false, disks: [] },
  raid: { available: true, arrays: [] },
  lvm: { available: false, volumes: [] },
  updates: { available: true, count: 0, security: 0, packages: [], truncated: false },
  units: { failed: { available: true, units: [] }, timers: { available: true, timers: [] } },
  cockpit: { installed: false, active: false, listening: false, pcp: { pmcd: null, pmlogger: null, pmproxy: null } }
};

describe('Platten', () => {
  it('nimmt das Schlimmste', () => {
    const data = {
      ...empty,
      smart: { available: true, disks: [{ device: 'sda', model: '', state: 'ok' as const, temperature: 30, power_on_hours: 1, wear_percent: null, problems: {}, capacity_bytes: 1 }] },
      raid: { available: true, arrays: [{ name: 'md0', level: 'raid1', state: 'active', devices: [], status: 'U_', sync: '', health: 'failed' as const }] }
    };
    expect(worstStorage(data)).toBe('failed');
    expect(worstStorage(empty)).toBe('unknown');
    expect(hasStorage(empty)).toBe(false);
    expect(hasStorage(data)).toBe(true);
    expect(diskDot('kaputt')).toBe('bg-muted-foreground/40');
  });

  it('nennt auffällige Platten für das Widget, defekte zuerst', () => {
    const disk = (device: string, state: 'ok' | 'warning' | 'failed', problems: Record<string, number> = {}) => ({
      device, model: 'WDC', state, temperature: 30, power_on_hours: 1, wear_percent: null, problems, capacity_bytes: 1
    });
    const data = {
      ...empty,
      smart: { available: true, disks: [disk('sda', 'warning', { reallocated: 8 }), disk('sdb', 'ok'), disk('sdc', 'failed')] },
      raid: { available: true, arrays: [{ name: 'md0', level: 'raid1', state: 'active', devices: [], status: 'U_', sync: '', health: 'warning' as const }] }
    };
    expect(storageProblems(data)).toEqual([
      { name: 'sdc', state: 'failed', detail: 'WDC', problems: {} },
      { name: 'sda', state: 'warning', detail: 'WDC', problems: { reallocated: 8 } },
      { name: 'md0', state: 'warning', detail: 'RAID [U_]', problems: {} }
    ]);
    expect(storageProblems(empty)).toEqual([]);
  });
});

describe('Verlauf', () => {
  const p = (t: string, extra: Partial<HistoryPoint>): HistoryPoint => ({
    t, cpu: null, load: null, mem: null, disk_read: null, disk_write: null, net_in: null, net_out: null, ...extra
  });
  it('lässt Zeilen ohne Werte weg und paart Lesen/Schreiben', () => {
    const points = [p('a', { mem: 50 }), p('b', { cpu: 10, disk_read: 1, disk_write: 2 })];
    expect(seriesFor(points, 'cpu')).toEqual([{ t: 'b', a: 10 }]);
    expect(seriesFor(points, 'disk')).toEqual([{ t: 'b', a: 1, b: 2 }]);
    expect(seriesFor(points, 'mem')).toHaveLength(1);
  });
  it('formatiert Raten', () => {
    expect(formatRate(null, 'de')).toBe('–');
    expect(formatRate(1536, 'de')).toBe('1,5 KB/s');
    expect(formatRate(5 * 1024 * 1024, 'en')).toBe('5 MB/s');
  });
  it('sagt relativ', () => {
    const now = Date.parse('2026-10-30T10:00:00Z');
    expect(relative(null, now, 'de')).toBe('–');
    expect(relative('2026-10-30T12:00:00Z', now, 'en')).toBe('in 2 hr.');
  });
});
