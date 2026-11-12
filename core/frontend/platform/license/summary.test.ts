import { describe, expect, it } from 'vitest';
import { licensePoints, licenseTexts } from './summary.ts';

describe('Kurzfassung und Volltexte nach dem Produkt', () => {
  it('ohne Rechtstexte des Produkts (Starter, Kopie des Core): AGPL und Urheber, kein Punkt zur Marke', () => {
    expect(licenseTexts([])).toEqual(['agpl', 'copyright']);
    expect(licensePoints([]).map((p) => p.id)).not.toContain('brand');
  });

  it('mit Markenrichtlinie (WebSuite): alle Texte und der Punkt zur Marke', () => {
    expect(licenseTexts(['terms', 'trademarks', 'commercial'])).toEqual(['agpl', 'terms', 'trademarks', 'commercial', 'copyright']);
    expect(licensePoints(['trademarks']).map((p) => p.id)).toContain('brand');
  });
});
