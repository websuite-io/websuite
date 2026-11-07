import { describe, expect, it } from 'vitest';
import {
  availabilityTone,
  badParts,
  checkDot,
  formatAvailability,
  formatBytes,
  formatDuration,
  loadTone,
  partDot,
  secondsSince,
  sortApps,
  usageTone
} from './serverHealth';

describe('Gesundheit', () => {
  it('färbt nach den Schwellen', () => {
    expect(usageTone(84.9)).toBe('ok');
    expect(usageTone(85)).toBe('warn');
    expect(usageTone(95)).toBe('critical');
    expect(usageTone(70, 60, 80)).toBe('warn');
    expect(usageTone(null)).toBe('none');
  });

  it('Punkte der Prüfungen und Teile nur über Tokens', () => {
    expect(checkDot({ ok: true })).toBe('bg-success');
    expect(checkDot({ ok: false })).toBe('bg-destructive');
    expect(checkDot({ ok: null })).toContain('muted');
    expect(partDot('down')).toBe('bg-destructive');
    expect(partDot('seltsam')).toContain('muted');
  });

  it('rote Apps zuerst, Teile die nicht laufen', () => {
    const apps = sortApps([
      { name: 'B', health: 'running' as const },
      { name: 'A', health: 'running' as const },
      { name: 'Z', health: 'failed' as const },
      { name: 'M', health: 'degraded' as const }
    ]);
    expect(apps.map((a) => a.name)).toEqual(['Z', 'M', 'A', 'B']);
    const parts = [
      { name: 'web', state: 'up' },
      { name: 'db', state: 'down' }
    ] as never;
    expect(badParts({ parts }).map((p) => p.name)).toEqual(['db']);
  });

  it('Größen und Dauern kurz', () => {
    expect(formatBytes(512 * 1024 ** 2)).toBe('512 MiB');
    expect(formatBytes(1.5 * 1024 ** 3)).toBe('1.5 GiB');
    expect(formatBytes(120 * 1024 ** 3)).toBe('120 GiB');
    expect(formatDuration(45)).toBe('45 s');
    expect(formatDuration(720)).toBe('12 min');
    expect(formatDuration(3 * 3600 + 300)).toBe('3 h 5 min');
    expect(formatDuration(2 * 86400 + 4 * 3600)).toBe('2 d 4 h');
    expect(formatDuration(null)).toBe('–');
    expect(secondsSince('2026-10-27T10:00:00Z', Date.parse('2026-10-27T10:01:00Z'))).toBe(60);
    expect(secondsSince(null)).toBeNull();
  });

  it('Verfügbarkeit und Last', () => {
    expect(formatAvailability(100)).toBe('100 %');
    expect(formatAvailability(99.8264)).toBe('99.826 %');
    expect(formatAvailability(95.5)).toBe('95.5 %');
    expect(availabilityTone(99.95)).toBe('ok');
    expect(availabilityTone(99.5)).toBe('warn');
    expect(availabilityTone(90)).toBe('critical');
    expect(loadTone(1, 4)).toBe('ok');
    expect(loadTone(4, 4)).toBe('warn');
    expect(loadTone(9, 4)).toBe('critical');
  });
});
