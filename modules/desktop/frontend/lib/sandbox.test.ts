import { describe, expect, it } from 'vitest';
import { FOREIGN_SANDBOX, OWN_SANDBOX, linkSandbox } from './sandbox';

const ORIGIN = 'https://suite.example.org';

describe('linkSandbox', () => {
  it('fremde Seiten mit eigenen Keksen', () => {
    expect(linkSandbox('https://cloud.example.org/apps', ORIGIN)).toBe(FOREIGN_SANDBOX);
    expect(linkSandbox('http://suite.example.org/', ORIGIN)).toBe(FOREIGN_SANDBOX); // anderes Schema
    expect(linkSandbox('https://suite.example.org:8443/', ORIGIN)).toBe(FOREIGN_SANDBOX); // anderer Port
  });

  it('die eigene Herkunft nie mit allow-same-origin', () => {
    for (const url of ['https://suite.example.org/crm', 'https://SUITE.example.org/x?y=1#z', 'https://suite.example.org']) {
      expect(linkSandbox(url, ORIGIN)).toBe(OWN_SANDBOX);
    }
    expect(OWN_SANDBOX).not.toContain('allow-same-origin');
    expect(OWN_SANDBOX).not.toContain('allow-top-navigation');
  });
});
