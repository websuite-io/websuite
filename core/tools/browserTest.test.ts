import { existsSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { findTests, parseArgs } from './browser-test.mjs';

// In der veröffentlichten Kopie des Core (`websuite-io/modulstack`) gibt es WebSuite und ihre Module nicht.
const websuite = existsSync('products/websuite/product.json');

describe('Browser-Tests', () => {
  it('liest die Argumente', () => {
    expect(parseArgs([])).toEqual({ only: '', headed: false, keep: false });
    expect(parseArgs(['--nur', 'desktop', '--sichtbar', '--behalten'])).toEqual({ only: 'desktop', headed: true, keep: true });
    expect(() => parseArgs(['--zu'])).toThrow(/Unbekannte Option/);
  });

  it('findet die Tests der Designs des Core', () => {
    const found = findTests();
    expect(found.some((t) => t.owner === 'core' && t.file.endsWith('core/designs/standard/knopf-kontrast.browser.mjs'))).toBe(true);
  });

  it.runIf(websuite)('findet die Tests beim Modul', () => {
    const found = findTests();
    expect(found.some((t) => t.owner === 'desktop' && t.file.endsWith('desktop.browser.mjs'))).toBe(true);
    expect(found.every((t) => t.file.endsWith('.browser.mjs'))).toBe(true);
  });
});
