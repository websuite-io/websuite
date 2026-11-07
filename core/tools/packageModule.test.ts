import { describe, expect, it } from 'vitest';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import JSZip from 'jszip';
import { contentManifest, packFolder } from './pack-module.mjs';
import { buildPackage, folderOf, parseArgs, shippedModules, upsertVersion, versionKey } from './package-module.mjs';

const MANIFEST = { name: 'kunde', label: 'Kunde', version: '0.2.0', requires_core: '>=1.0.2,<2.0', depends_on: [], permissions: ['db'] };

/** Ein Baum mit einem Produkt, einem Modul der WebSuite und einem Kunden-Modul daneben. */
function baum() {
  const root = mkdtempSync(join(tmpdir(), 'paket-'));
  mkdirSync(join(root, 'products', 'websuite'), { recursive: true });
  writeFileSync(join(root, 'products', 'websuite', 'product.json'), JSON.stringify({ name: 'websuite', modules: ['crm'] }));
  mkdirSync(join(root, 'modules', 'crm'), { recursive: true });
  writeFileSync(join(root, 'modules', 'crm', 'module.json'), JSON.stringify({ ...MANIFEST, name: 'crm' }));
  const kunde = join(root, 'kunde');
  mkdirSync(join(kunde, 'frontend'), { recursive: true });
  mkdirSync(join(kunde, '.git'), { recursive: true });
  writeFileSync(join(kunde, 'module.json'), JSON.stringify(MANIFEST));
  writeFileSync(join(kunde, 'frontend', 'module.ts'), 'export function register() {}\n');
  writeFileSync(join(kunde, '.git', 'HEAD'), 'versteckt');
  return { root, kunde };
}

describe('Community-Paket (Core 1.3.9)', () => {
  it('liest die Argumente - und lehnt das alte Veröffentlichen ab', () => {
    expect(parseArgs(['../kunde'])).toEqual({ target: '../kunde', katalog: null, url: '', sign: false, changes: '' });
    expect(parseArgs(['kunde', '--katalog', 'k.json', '--url', 'https://x/k.zip', '--sign'])).toMatchObject({
      katalog: 'k.json',
      url: 'https://x/k.zip',
      sign: true
    });
    expect(() => parseArgs([])).toThrow(/Aufruf/);
    expect(() => parseArgs(['crm', 'beta'])).toThrow(/nicht mehr einzeln/);
    expect(() => parseArgs(['crm', '--push'])).toThrow(/nicht mehr einzeln/);
    expect(() => parseArgs(['k', '--url', 'http://x'])).toThrow(/https/);
  });

  it('packt einen beliebigen Ordner, ohne versteckte Dateien', async () => {
    const { root, kunde } = baum();
    expect(folderOf(kunde, root)).toBe(kunde);
    const result = await buildPackage(parseArgs([kunde]), () => {}, root);
    expect(result).toMatchObject({ name: 'kunde', version: '0.2.0' });
    const zip = await JSZip.loadAsync((await import('node:fs')).readFileSync(result.path));
    expect(Object.keys(zip.files).sort()).toEqual(['frontend/module.ts', 'module.json']);
  });

  it('baut kein Paket für ein Modul der WebSuite', async () => {
    const { root } = baum();
    expect(shippedModules(root)).toEqual(new Set(['crm']));
    await expect(buildPackage(parseArgs(['crm']), () => {}, root)).rejects.toThrow(/reist mit ihrem Release/);
  });

  it('trägt eine Version in einen Katalog ein, die neueste oben', async () => {
    const { root, kunde } = baum();
    const katalog = join(root, 'katalog.json');
    await buildPackage(parseArgs([kunde, '--katalog', katalog]), () => {}, root);
    const data = JSON.parse((await import('node:fs')).readFileSync(katalog, 'utf8'));
    expect(data.packages[0]).toMatchObject({ kind: 'module', name: 'kunde' });
    expect(data.packages[0].versions[0]).toMatchObject({ version: '0.2.0', url: 'kunde-0.2.0.zip', permissions: ['db'] });
    const neu = upsertVersion(data, { ...MANIFEST, version: '0.10.0' }, { url: 'u', sha256: 'b'.repeat(64) });
    expect(neu.packages[0].versions.map((v: { version: string }) => v.version)).toEqual(['0.10.0', '0.2.0']);
    expect(() => upsertVersion({ catalog: 2 }, MANIFEST, { url: 'u', sha256: 's' })).toThrow(/Katalogformat/);
    expect(versionKey('0.7.0-beta.2')[3]).toBe(1);
  });

  it('rechnet die Inhaltsliste wie der Store (sources.content_manifest)', async () => {
    const entries = [
      { inside: 'module.json', content: Buffer.from('{"name":"x"}') },
      { inside: 'a/b.txt', content: Buffer.from('hi\n') },
      { inside: 'Z.md', content: Buffer.from('z') }
    ];
    // Derselbe Wert steht in modules/store/backend/test_sources.py - beide Seiten rechnen gleich.
    expect(createHash('sha256').update(contentManifest(entries)).digest('hex')).toBe(
      '2171e9221444b3bacfa55b82f856422c7ac0cb19e4a71faa32af32c52a4f15ab'
    );
    const { kunde } = baum();
    const packed = await packFolder(kunde, join(kunde, '..', 'x.zip'));
    expect(packed.manifest.toString()).toMatch(/ {2}frontend\/module\.ts\n[0-9a-f]{64} {2}module\.json\n$/);
  });
});
