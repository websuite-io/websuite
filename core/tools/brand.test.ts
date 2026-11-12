import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { brandStyle, productFolder, readBrand } from './brand.mjs';

function product(brand: Record<string, string>) {
  const root = mkdtempSync(join(tmpdir(), 'marke-'));
  mkdirSync(join(root, 'products', 'probe'), { recursive: true });
  writeFileSync(join(root, 'products', 'probe', 'product.json'), JSON.stringify({ name: 'probe', brand }));
  process.env.MODULSTACK_PRODUCT = 'probe';
  return root;
}

afterEach(() => {
  delete process.env.MODULSTACK_PRODUCT;
});

describe('Markenfarbe', () => {
  it('ohne Farbe bleibt das Blau aus app.css', () => {
    expect(brandStyle({ name: 'x' })).toBe('');
  });

  it('mit Farbe: hell und dunkel, ohne dunkle aufgehellt', () => {
    expect(brandStyle({ color: '#1D4ED8', color_dark: '#4AA0FF' })).toBe('--brand: #1D4ED8; --brand-dark: #4AA0FF');
    expect(brandStyle({ color: '#0077ED' })).toContain('color-mix(in oklch, #0077ED 70%, white)');
  });

  it('nimmt nur eine Hex-Farbe - sie landet in einem style-Attribut', () => {
    expect(readBrand(product({ color: '#0077ed' })).color).toBe('#0077ed');
    for (const bad of ['blue', '#0077ED; --x: url(a)', '"><script>', '#07E']) {
      expect(() => readBrand(product({ color: bad }))).toThrow(/Farbe/);
    }
  });
});

describe('Produkt ohne festen Namen', () => {
  it('nimmt das einzige Produkt und findet frühere Namen', () => {
    const root = mkdtempSync(join(tmpdir(), 'produkt-'));
    mkdirSync(join(root, 'products', 'websuite'), { recursive: true });
    writeFileSync(join(root, 'products', 'websuite', 'product.json'), JSON.stringify({ name: 'websuite', aliases: ['modulstack_app'] }));
    expect(productFolder(root, '')).toBe('websuite');
    expect(productFolder(root, 'modulstack_app')).toBe('websuite');
    mkdirSync(join(root, 'products', 'zwei'));
    writeFileSync(join(root, 'products', 'zwei', 'product.json'), '{}');
    expect(productFolder(root, '')).toBe('');
  });
});

describe('Anmeldedienst des Produkts', () => {
  function withOidc(oidc: unknown) {
    const root = mkdtempSync(join(tmpdir(), 'marke-'));
    mkdirSync(join(root, 'products', 'probe'), { recursive: true });
    writeFileSync(join(root, 'products', 'probe', 'product.json'), JSON.stringify({ name: 'probe', brand: {}, oidc }));
    process.env.MODULSTACK_PRODUCT = 'probe';
    return root;
  }

  it('nimmt oidc.name aus product.json - für {oidc} in den Texten', () => {
    expect(readBrand(withOidc({ name: 'Libre Workspace' })).oidc).toBe('Libre Workspace');
    expect(readBrand(product({})).oidc).toBe('');
  });

  it('lehnt einen falschen Namen ab', () => {
    expect(() => readBrand(withOidc({ name: 42 }))).toThrow(/oidc.name/);
  });
});

describe('Quellcode des Produkts (AGPL § 13)', () => {
  function withLegal(legal: unknown) {
    const root = mkdtempSync(join(tmpdir(), 'marke-'));
    mkdirSync(join(root, 'products', 'probe'), { recursive: true });
    writeFileSync(join(root, 'products', 'probe', 'product.json'), JSON.stringify({ name: 'probe', brand: {}, legal }));
    process.env.MODULSTACK_PRODUCT = 'probe';
    return root;
  }

  it('nimmt legal.source_url, sonst die Webseite des Core', () => {
    expect(readBrand(withLegal({ source_url: 'https://github.com/websuite-io' })).source).toBe('https://github.com/websuite-io');
    expect(readBrand(withLegal({})).source).toBe('https://modulstack.app');
  });

  it('nur https', () => {
    expect(() => readBrand(withLegal({ source_url: 'javascript:alert(1)' }))).toThrow(/source_url/);
  });

  it('nennt die Rechtstexte des Produkts - ohne Angabe (Starter) keine', () => {
    expect(readBrand(withLegal({ terms: 'licenses/a.md', trademarks: 'licenses/b.md' })).legal).toBe('terms,trademarks');
    expect(readBrand(withLegal({ source_url: 'https://example.org' })).legal).toBe('');
  });
});

describe('Markenfarbe lesbar (Core 1.3.8)', () => {
  it('dunkelt eine Marke ab, auf der weiße Schrift zu schwach ist', async () => {
    const { contrast, readableBrand } = await import('./brand.mjs');
    expect(contrast('#ffffff', '#000000')).toBeCloseTo(21, 0);
    expect(contrast('#0077ED', '#ffffff')).toBeLessThan(4.5);
    const fixed = readableBrand('#0077ED');
    expect(fixed).not.toBe('#0077ED');
    expect(contrast(fixed, '#ffffff')).toBeGreaterThanOrEqual(4.75);
    // Schon dunkel genug oder so hell, dass dunkle Schrift darauf steht: bleibt.
    expect(readableBrand('#1D4ED8')).toBe('#1D4ED8');
    expect(readableBrand('#FFE066')).toBe('#FFE066');
    expect(brandStyle({ color: '#0077ED', color_dark: '#4AA0FF' })).toBe(`--brand: ${fixed}; --brand-dark: #4AA0FF`);
  });
});
