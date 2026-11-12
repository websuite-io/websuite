import { existsSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { BRAND } from '#core/design/brand/brand.ts';
import { de } from './de';
import { en } from './en';
import { translate } from './translate';

// In der veröffentlichten Kopie des Core (`websuite-io/modulstack`) gibt es WebSuite und ihre Module nicht.
const websuite = existsSync('products/websuite/product.json');

/**
 * `{oidc}` - der Anmeldedienst des Produkts (`oidc.name` in `product.json`), eingesetzt von `t()`.
 * Die Tests laufen mit dem echten Produkt (`virtual:brand` in `vitest.config.ts`): WebSuite.
 */
describe('{oidc} in den Texten', () => {
  it.runIf(websuite)('kommt aus dem Produkt: WebSuite nennt Libre Workspace', () => {
    expect(BRAND.oidc).toBe('Libre Workspace');
  });

  it('ergibt die bisherigen Sätze - der Core nennt den Dienst nicht mehr selbst', () => {
    const vars = { oidc: 'Libre Workspace' };
    expect(translate({ de, en }, 'de', 'auth.login.oidc', vars)).toBe('Mit Libre Workspace anmelden');
    expect(translate({ de, en }, 'en', 'auth.login.oidc', vars)).toBe('Sign in with Libre Workspace');
    expect(JSON.stringify(de)).not.toContain('Libre Workspace');
  });
});

describe('Quellcode-Link', () => {
  it.runIf(websuite)('kommt aus dem Produkt: WebSuite verlinkt seine Organisation', () => {
    expect(BRAND.source).toBe('https://forgejo.bit-tag.com/websuite-io/websuite');
  });
});
