import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { NAMESPACE, signCatalog, signingKey } from './sign-catalog.mjs';

const hasSshKeygen = (() => {
  try {
    execFileSync('ssh-keygen', ['-?'], { stdio: 'ignore' });
    return true;
  } catch (error) {
    // ssh-keygen -? endet mit Fehlercode, ist aber da - nur „nicht gefunden“ heisst: fehlt.
    return (error as NodeJS.ErrnoException).code !== 'ENOENT';
  }
})();

describe('Katalog signieren', () => {
  it('nimmt den Schlüssel aus der Umgebung', () => {
    expect(signingKey({ MODULSTACK_SIGNING_KEY: '/x/schluessel' })).toBe('/x/schluessel');
    expect(signingKey({})).toMatch(/modulstack-release$/);
    expect(() => signCatalog('/gibts/nicht.json', '/gibts/nicht')).toThrow(/Kein Schlüssel/);
  });

  it.skipIf(!hasSshKeygen)('signiert so, dass ssh-keygen es prüft wie der Server', () => {
    const dir = mkdtempSync(join(tmpdir(), 'katalog-'));
    const key = join(dir, 'release');
    execFileSync('ssh-keygen', ['-q', '-t', 'ed25519', '-N', '', '-C', 'test', '-f', key]);
    const katalog = join(dir, 'katalog.json');
    writeFileSync(katalog, '{"catalog":1,"packages":[]}\n');
    signCatalog(katalog, key);
    signCatalog(katalog, key); // ein zweites Mal ersetzt die Signatur, statt zu fragen
    const allowed = join(dir, 'allowed_signers');
    writeFileSync(allowed, `release@test namespaces="${NAMESPACE}" ${readFileSync(`${key}.pub`, 'utf8')}`);
    const ok = execFileSync('ssh-keygen', ['-Y', 'verify', '-f', allowed, '-I', 'release@test', '-n', NAMESPACE, '-s', `${katalog}.sig`], {
      input: readFileSync(katalog)
    }).toString();
    expect(ok).toMatch(/Good/);
  });
});
