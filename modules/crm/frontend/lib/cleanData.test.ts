import { describe, expect, it } from 'vitest';
import { bucketOf, dueIn, endOfToday, fieldValue, fromLocalInput, toLocalInput } from './cleanData';

describe('Wiedervorlagen nach Tagen', () => {
  const now = new Date(2026, 10, 3, 10, 0); // 3. November, 10 Uhr Ortszeit

  it('teilt überfällig, heute, später und erledigt', () => {
    expect(bucketOf({ due_at: new Date(2026, 10, 2, 23, 59).toISOString(), done_at: null }, now)).toBe('overdue');
    expect(bucketOf({ due_at: new Date(2026, 10, 3, 8, 0).toISOString(), done_at: null }, now)).toBe('today');
    expect(bucketOf({ due_at: new Date(2026, 10, 3, 23, 59).toISOString(), done_at: null }, now)).toBe('today');
    expect(bucketOf({ due_at: new Date(2026, 10, 4, 0, 0).toISOString(), done_at: null }, now)).toBe('later');
    expect(bucketOf({ due_at: new Date(2026, 10, 1).toISOString(), done_at: now.toISOString() }, now)).toBe('done');
  });

  it('kennt das Ende des Tags in Ortszeit', () => {
    expect(new Date(endOfToday(now)).getTime()).toBe(new Date(2026, 10, 4, 0, 0).getTime());
  });

  it('schlägt Fälligkeiten um 9 Uhr vor und rechnet datetime-local hin und zurück', () => {
    expect(dueIn(1, now)).toBe('2026-11-04T09:00');
    expect(dueIn(7, now)).toBe('2026-11-10T09:00');
    const iso = fromLocalInput('2026-11-04T09:30');
    expect(toLocalInput(iso)).toBe('2026-11-04T09:30');
    expect(toLocalInput(null)).toBe('');
  });

  it('zeigt leere Werte der Vorschau als Strich', () => {
    expect(fieldValue('')).toBe('–');
    expect(fieldValue(null)).toBe('–');
    expect(fieldValue('Acme')).toBe('Acme');
  });
});
