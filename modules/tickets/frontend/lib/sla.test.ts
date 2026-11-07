import { describe, expect, it } from 'vitest';
import { roughDuration, slaLines, worstState, type SlaSettings, slaAnywhere, slaFor } from './sla';

const settings: SlaSettings = { enabled: true, targets: { high: { response: 60, resolve: 480 } } };
const created = '2026-10-22T08:00:00Z';
const at = (iso: string) => new Date(iso);

describe('slaLines', () => {
  it('ohne Einstellung oder Frist nichts', () => {
    expect(slaLines({ priority: 'high', created_at: created, closed_at: null }, null)).toEqual([]);
    expect(slaLines({ priority: 'low', created_at: created, closed_at: null }, settings)).toEqual([]);
    expect(slaLines({ priority: 'high', created_at: created, closed_at: null }, { ...settings, enabled: false })).toEqual([]);
  });

  it('ok, bald, überfällig', () => {
    const t = { priority: 'high', created_at: created, closed_at: null };
    expect(slaLines(t, settings, at('2026-10-22T08:10:00Z'))[0].state).toBe('ok');
    expect(slaLines(t, settings, at('2026-10-22T08:50:00Z'))[0].state).toBe('soon');
    const spaet = slaLines(t, settings, at('2026-10-22T09:30:00Z'));
    expect(spaet[0].state).toBe('breached');
    expect(spaet[0].distance).toBe(30 * 60_000);
    expect(worstState(spaet)).toBe('breached');
  });

  it('beantwortet und erledigt: in der Frist oder zu spät', () => {
    const t = { priority: 'high', created_at: created, closed_at: '2026-10-22T20:00:00Z', first_response_at: '2026-10-22T08:30:00Z' };
    const lines = slaLines(t, settings, at('2026-10-23T08:00:00Z'));
    expect(lines.map((l) => l.state)).toEqual(['met', 'late']);
    expect(worstState(lines)).toBe('late');
  });
});

describe('roughDuration', () => {
  it('Minuten, Stunden, Tage', () => {
    expect(roughDuration(45 * 60_000)).toEqual({ key: 'min', n: 45 });
    expect(roughDuration(3 * 3600_000)).toEqual({ key: 'h', n: 3 });
    expect(roughDuration(3 * 86400_000)).toEqual({ key: 'd', n: 3 });
  });
});

describe('Fristen je Unternehmen (Core 1.3.5, Stufe 6)', () => {
  const overview = {
    enabled: false,
    targets: {},
    companies: { om: { enabled: true, targets: { high: { response: 60 } } } }
  };
  it('nimmt die Fristen des Unternehmens, sonst die für alle', () => {
    expect(slaFor(overview, 'om')?.enabled).toBe(true);
    expect(slaFor(overview, 'bt')?.enabled).toBe(false);
    expect(slaFor(null, 'om')).toBeNull();
    expect(slaAnywhere(overview)).toBe(true);
    expect(slaAnywhere({ enabled: false, targets: {} })).toBe(false);
    const created = new Date(Date.now() - 2 * 3_600_000).toISOString();
    expect(slaLines({ priority: 'high', created_at: created, closed_at: null, company_id: 'om' }, overview)[0]?.state).toBe('breached');
    expect(slaLines({ priority: 'high', created_at: created, closed_at: null, company_id: 'bt' }, overview)).toEqual([]);
  });
});

describe('slaLines mit Geschäftszeiten (Ticket 0.6)', () => {
  it('nimmt den Zeitpunkt vom Server und rechnet „bald“ bis dorthin', () => {
    // Freitag 16:30 angelegt, 1 h Arbeitszeit: fällig Montag 08:30 (vom Server).
    const t = { priority: 'high', created_at: '2026-10-30T15:30:00Z', closed_at: null, response_due_at: '2026-11-02T07:30:00Z' };
    const samstag = slaLines(t, settings, at('2026-10-31T12:00:00Z'));
    expect(samstag[0].state).toBe('ok');
    expect(samstag[0].due.toISOString()).toBe('2026-11-02T07:30:00.000Z');
    expect(slaLines(t, settings, at('2026-11-01T22:00:00Z'))[0].state).toBe('soon');
    expect(slaLines(t, settings, at('2026-11-02T08:00:00Z'))[0].state).toBe('breached');
  });
});
