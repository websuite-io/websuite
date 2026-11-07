import { describe, expect, it } from 'vitest';
import { ago, barHeight, move, normalizeSites, siteLabel, weatherKind } from './web';

describe('Dienste und Feeds aus den Einstellungen', () => {
  it('nimmt nur Adressen aus dem Web, ohne Doppelte, höchstens so viele wie erlaubt', () => {
    expect(
      normalizeSites(
        ['https://a.example', { title: 'B', url: 'javascript:alert(1)' }, { title: 'A2', url: 'https://a.example' }, { url: 'b.example', icon: 'Server' }, 7],
        5
      )
    ).toEqual([
      { title: '', url: 'https://a.example/' },
      { title: '', url: 'https://b.example/', icon: 'Server' }
    ]);
    expect(normalizeSites(['https://a.example', 'https://b.example'], 1)).toHaveLength(1);
    expect(normalizeSites('x', 3)).toEqual([]);
  });

  it('nennt einen Dienst ohne Titel nach seinem Host', () => {
    expect(siteLabel({ title: '', url: 'https://www.cloud.example/x' })).toBe('cloud.example');
  });

  it('verschiebt nur innerhalb der Liste', () => {
    expect(move([1, 2, 3], 2, 0)).toEqual([3, 1, 2]);
    expect(move([1, 2, 3], -1, 0)).toEqual([1, 2, 3]);
  });
});

describe('Wetter', () => {
  it('ordnet die WMO-Codes', () => {
    expect([0, 2, 3, 45, 53, 63, 81, 73, 95, null].map(weatherKind)).toEqual([
      'clear', 'cloudy', 'overcast', 'fog', 'drizzle', 'rain', 'rain', 'snow', 'storm', 'clear'
    ]);
  });

  it('macht Balken zwischen 20 und 100 Prozent', () => {
    expect(barHeight(5, 5, 15)).toBe(20);
    expect(barHeight(15, 5, 15)).toBe(100);
    expect(barHeight(7, 7, 7)).toBe(60);
    expect(barHeight(null, 0, 1)).toBe(0);
  });
});

describe('Zeit seit einem Eintrag', () => {
  const now = new Date('2026-10-26T12:00:00Z');
  it('sagt Minuten, Stunden, Tage - und danach das Datum', () => {
    expect(ago('2026-10-26T11:30:00Z', now, 'de')).toBe('vor 30 Minuten');
    expect(ago('2026-10-26T09:00:00Z', now, 'de')).toBe('vor 3 Stunden');
    expect(ago('2026-10-25T12:00:00Z', now, 'en')).toBe('yesterday');
    expect(ago('2026-08-01T12:00:00Z', now, 'de')).toBe('1. Aug.');
    expect(ago(null, now, 'de')).toBe('');
  });
});
