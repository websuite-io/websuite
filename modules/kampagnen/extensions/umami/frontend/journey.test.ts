import { describe, expect, it } from 'vitest';
import { sourceOf, timeline } from './journey';
import type { JourneyEvent } from './types';

const step = (at: string, visit: string, extra: Partial<JourneyEvent> = {}): JourneyEvent => ({
  at, site: 'B', path: '/', query: '', referrer: '', kind: 'pageview', name: '', visit, ...extra
});

describe('Weg der Organisation', () => {
  it('nimmt die Kampagne aus der Adresse vor der verweisenden Seite', () => {
    expect(sourceOf(step('t', 'b', { query: 'utm_source=facebook&utm_campaign=herbst', referrer: 'facebook.com' }))).toBe('facebook · herbst');
    expect(sourceOf(step('t', 'b', { referrer: 'google.com' }))).toBe('google.com');
  });

  it('gruppiert nach Besuch und reiht die Anfrage ein', () => {
    const items = timeline({
      events: [
        step('2026-10-18T09:00:00Z', 'b1', { referrer: 'facebook.com' }),
        step('2026-10-18T09:02:00Z', 'b1', { path: '/preise' }),
        step('2026-10-19T10:00:00Z', 'b2')
      ],
      requests: [{ at: '2026-10-18T09:05:00Z', form: 'Kontakt', campaign: 'herbst' }]
    });
    expect(items.map((i) => i.type)).toEqual(['visit', 'request', 'visit']);
    expect(items[0].type === 'visit' && items[0].steps.length).toBe(2);
    expect(items[0].type === 'visit' && items[0].source).toBe('facebook.com');
  });
});
