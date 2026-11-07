import { afterEach, describe, expect, it, vi } from 'vitest';
import { axisTicks, change, daysOf, failureKind, loadSeries, points, relativeTime, ZahlenError, type Series } from './zahlen';

const SERIES: Series = {
  kind: 'crm.organization.created',
  label: 'crm.events.organizationCreated',
  days: 3,
  dates: ['2026-10-28', '2026-10-29', '2026-10-30'],
  values: [1, 0, 4],
  previous: [2, 2, 0],
  total: 5,
  previous_total: 4,
  truncated: false
};

afterEach(() => vi.unstubAllGlobals());

describe('Kennzahlen aus dem Ereignisspeicher', () => {
  it('Veränderung zum Zeitraum davor - ohne Vergleichswert keine erfundene Prozentzahl', () => {
    expect(change(5, 4)).toBeCloseTo(0.25);
    expect(change(2, 4)).toBeCloseTo(-0.5);
    expect(change(3, 0)).toBeNull();
    expect(change(0, 0)).toBeNull();
  });

  it('Zeitraum nur aus dem Angebot, sonst die Vorgabe', () => {
    expect(daysOf('30', ['7', '30'], '7')).toBe(30);
    expect(daysOf('3650', ['7', '30'], '7')).toBe(7);
    expect(daysOf(undefined, ['7', '30'], '7')).toBe(7);
  });

  it('Punkte je Tag mit kurzem Datum und Wert davor', () => {
    const p = points(SERIES, 'de-DE');
    expect(p.map((x) => x.label)).toEqual(['28.10.', '29.10.', '30.10.']);
    expect(p.map((x) => [x.value, x.previous])).toEqual([[1, 2], [0, 2], [4, 0]]);
  });

  it('höchstens fünf Beschriftungen auf der Zeitachse', () => {
    const labels = Array.from({ length: 30 }, (_, i) => `${i + 1}.`);
    expect(axisTicks(labels)).toHaveLength(5);
    expect(axisTicks(labels.slice(0, 4))).toEqual(labels.slice(0, 4));
  });

  it('Zeit relativ in der Sprache der Oberfläche', () => {
    const now = new Date('2026-10-30T12:00:00Z');
    expect(relativeTime('2026-10-30T11:55:00Z', now, 'de-DE')).toBe('vor 5 Minuten');
    expect(relativeTime('2026-10-29T12:00:00Z', now, 'de-DE')).toBe('gestern');
    expect(relativeTime('2026-10-30T09:00:00Z', now, 'en-US')).toBe('3 hours ago');
    expect(relativeTime('2026-10-30T11:59:50Z', now, 'en-US')).toBe('now');
  });

  it('404 heißt: die Zahl fehlt (einrichten), alles andere ist ein Fehler', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ detail: 'Diese Zahl gibt es hier nicht.' }), { status: 404 })));
    const error = await loadSeries('x.y.z', 7).catch((e) => e);
    expect(error).toBeInstanceOf(ZahlenError);
    expect(error.status).toBe(404);
    expect(failureKind(error)).toBe('setup');
    expect(failureKind(new ZahlenError('kaputt', 500))).toBe('error');
    expect(failureKind(new Error('Netz'))).toBe('error');
  });

  it('fragt den Server mit Art und Zeitraum', async () => {
    const fetch = vi.fn(async () => new Response(JSON.stringify(SERIES), { status: 200 }));
    vi.stubGlobal('fetch', fetch);
    expect((await loadSeries('crm.organization.created', 30)).total).toBe(5);
    expect(String((fetch.mock.calls[0] as unknown[])[0])).toBe('/api/dashboard/zahlen/series?kind=crm.organization.created&days=30');
  });
});
