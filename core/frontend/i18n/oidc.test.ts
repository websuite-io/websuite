import { describe, expect, it } from 'vitest';
import { BRAND } from '#core/design/brand/brand.ts';
import { de } from './de';
import { en } from './en';
import { translate } from './translate';

/**
 * `{oidc}` - der Anmeldedienst des Produkts (`oidc.name` in `product.json`), eingesetzt von `t()`.
 * Die Tests laufen mit dem echten Produkt (`virtual:brand` in `vitest.config.ts`): WebSuite.
 */
describe('{oidc} in den Texten', () => {
  it('kommt aus dem Produkt: WebSuite nennt Libre Workspace', () => {
    expect(BRAND.oidc).toBe('Libre Workspace');
  });

  it('ergibt die bisherigen Sätze - der Core nennt den Dienst nicht mehr selbst', () => {
    const vars = { oidc: BRAND.oidc };
    expect(translate({ de, en }, 'de', 'auth.login.oidc', vars)).toBe('Mit Libre Workspace anmelden');
    expect(translate({ de, en }, 'en', 'auth.login.oidc', vars)).toBe('Sign in with Libre Workspace');
    expect(JSON.stringify(de)).not.toContain('Libre Workspace');
  });
});

describe('Quellcode-Link', () => {
  it('kommt aus dem Produkt: WebSuite verlinkt seine Organisation', () => {
    expect(BRAND.source).toBe('https://github.com/websuite-io');
  });
});
