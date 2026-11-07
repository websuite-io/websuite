import { describe, expect, it } from 'vitest';
import { offsetLabel, validZones, zoneLabel } from './clock';

describe('Zeitzonen der Uhr', () => {
  it('nimmt nur Zonen, die der Browser kennt', () => {
    expect(validZones([{ timezone: 'America/New_York', label: 'New York' }, { timezone: 'Mars/Olympus' }, 'Asia/Tokyo', 3])).toEqual([
      { timezone: 'America/New_York', label: 'New York' },
      { timezone: 'Asia/Tokyo' }
    ]);
  });

  it('nennt eine Zone ohne Bezeichnung nach ihrer Stadt', () => {
    expect(zoneLabel({ timezone: 'America/Los_Angeles' })).toBe('Los Angeles');
  });

  it('gibt den Abstand in Stunden an', () => {
    expect(offsetLabel(Intl.DateTimeFormat().resolvedOptions().timeZone, new Date())).toBe('±0');
  });
});
