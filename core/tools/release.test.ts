import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { businessOwner, RELEASE_NAMESPACE, checksumLine, businessCoreRepo, coreEntries, coreRepo, newestVersion, releaseText, releaseSigners, communityReady, communityRepo, IMAGE_RECIPE, imageTags, nextAlphaTag, nextBetaTag, parseArgs, publicationProblems, retry, stableTags } from './release.mjs';

const TAGS = ['v1.2.0', 'v1.3.0-beta.2', 'v1.3.0-beta.17', 'v1.3.0-beta.9', 'scripts-v0.8.1', 'v1.3.0-beta.x'];

describe('Version freigeben', () => {
  it('liest die Argumente', () => {
    expect(parseArgs(['beta'])).toEqual({ kind: 'beta', push: false, skipChecks: false, security: false });
    expect(parseArgs(['alpha', '--push'])).toEqual({ kind: 'alpha', push: true, skipChecks: false, security: false });
    // Das Business-Image nachholen, wenn `business` beim Bauen abbrach.
    expect(parseArgs(['image', '--push'])).toEqual({ kind: 'image', push: true, skipChecks: false, security: false });
    expect(parseArgs(['business', '--push', '--skip-checks'])).toEqual({ kind: 'business', push: true, skipChecks: true, security: false });
    expect(parseArgs(['community'])).toEqual({ kind: 'community', push: false, skipChecks: false, security: false });
    expect(parseArgs(['core', '--push']).kind).toBe('core');
    expect(() => parseArgs(['stable'])).toThrow(/erst `business`/);
    expect(parseArgs(['beta', '--security']).security).toBe(true);
    expect(() => parseArgs([])).toThrow(/Aufruf/);
    expect(() => parseArgs(['rc'])).toThrow(/Unbekannte Stufe/);
    expect(() => parseArgs(['beta', 'business'])).toThrow(/Nur eine Stufe/);
    expect(() => parseArgs(['beta', '--force'])).toThrow(/Unbekannte Option/);
  });

  it('zählt die Beta numerisch weiter', () => {
    expect(nextBetaTag('1.3.0', TAGS)).toBe('v1.3.0-beta.18');
    expect(nextBetaTag('1.4.0', TAGS)).toBe('v1.4.0-beta.1');
    expect(() => nextBetaTag('1.2.0', TAGS)).toThrow(/schon ein Release/);
  });

  it('zählt Alpha-Stände nur bis zur ersten Beta', () => {
    expect(nextAlphaTag('1.4.0', TAGS)).toBe('v1.4.0-alpha.1');
    expect(nextAlphaTag('1.4.0', [...TAGS, 'v1.4.0-alpha.2', 'v1.4.0-alpha.10'])).toBe('v1.4.0-alpha.11');
    // Danach waere jeder Alpha-Stand aelter als die Beta.
    expect(() => nextAlphaTag('1.3.0', TAGS)).toThrow(/schon eine Beta/);
    expect(() => nextAlphaTag('1.2.0', TAGS)).toThrow(/schon eine Beta/);
  });

  it('macht die letzte Beta zum Release', () => {
    expect(stableTags('1.3.0', TAGS)).toEqual({ from: 'v1.3.0-beta.17', tag: 'v1.3.0' });
    expect(() => stableTags('1.4.0', TAGS)).toThrow(/Keine Beta/);
    expect(() => stableTags('1.2.0', TAGS)).toThrow(/gibt es schon/);
  });

  it('schreibt die Prüfsumme wie sha256sum', () => {
    expect(checksumLine(Buffer.from('abc'))).toBe(
      'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  websuite-prebuilt.tar.gz\n'
    );
  });

  it('Community erst nach 14 Tagen bei Business, ohne Ausnahme', () => {
    const tag = Date.UTC(2026, 10, 1);
    expect(() => communityReady('v1.3.1-beta.4', tag, tag + 13.9 * 86_400_000)).toThrow(/Community ab 2026-11-15/);
    expect(() => communityReady('v1.3.1-beta.4', tag, tag + 14 * 86_400_000)).not.toThrow();
  });

  it('das erste öffentliche Release darf früher, und nur das', () => {
    const tag = Date.UTC(2026, 10, 7);
    expect(communityReady('v1.3.1-beta.4', tag, tag + 3_600_000, true)).toBe(true);
    expect(communityReady('v1.3.1-beta.4', tag, tag + 15 * 86_400_000, true)).toBe(false);
    expect(() => communityReady('v1.3.2-beta.1', tag, tag + 3_600_000, false)).toThrow(/Community ab/);
    // Einzeln entschieden (8.11.2026): v1.3.2 am selben Tag - nur genau diese Version.
    expect(communityReady('v1.3.2', tag, tag + 3_600_000, false)).toBe(true);
    expect(() => communityReady('v1.3.3', tag, tag + 3_600_000, false)).toThrow(/Community ab/);
  });

  it('findet das öffentliche Repository zu websuite-dev', () => {
    expect(communityRepo('https://forgejo.example/websuite-io/websuite-dev.git')).toBe('https://forgejo.example/websuite-io/websuite.git');
    expect(communityRepo('https://user:geheim@forgejo.example/websuite-io/websuite-dev')).toBe('https://forgejo.example/websuite-io/websuite.git');
    expect(() => communityRepo('https://forgejo.example/websuite-io/websuite.git')).toThrow(/Entwicklungs-Repository/);
    expect(communityRepo('https://forgejo.example/a/b.git', 'https://forgejo.example/a/c.git')).toBe('https://forgejo.example/a/c.git');
  });

  it('veröffentlicht nichts mit Vermerk oder verbotener Datei', () => {
    const verboten = /(^|\/)\.env$|\.sqlite3?$/;
    const verbotenMitExample = /(^|\/)\.env$|(^|\/)\.env\.[^/]+$/;
    expect(publicationProblems(['Feature: x', 'MCP für Claude Code'], ['core/a.py', 'x/.env.example'], verbotenMitExample, /\.env\.example$/)).toEqual([]);
    expect(publicationProblems([], ['x/.env.local'], verbotenMitExample, /\.env\.example$/)).toHaveLength(1);
    const probleme = publicationProblems(['Fix\n\nCo-Authored-By: Jemand <a@b>'], ['CLAUDE.md', 'modules/x/.claude/s.md', 'db.sqlite3', '.env'], verboten);
    expect(probleme).toHaveLength(2);
    expect(probleme[0]).toMatch(/1 Commit-Texte mit Vermerk/);
    expect(probleme[1]).toMatch(/CLAUDE\.md, modules\/x\/\.claude\/s\.md, db\.sqlite3, \.env/);
  });

  it('wartet, solange Forgejo ein frisch gefülltes Repository noch leer nennt', async () => {
    let calls = 0;
    const value = await retry(async () => {
      calls += 1;
      if (calls < 3) throw new Error('422 {"message":"repo is empty"}');
      return 'ok';
    }, /repo is empty/, [1, 1, 1]);
    expect([value, calls]).toEqual(['ok', 3]);
    await expect(retry(async () => { throw new Error('500 anders'); }, /repo is empty/, [1])).rejects.toThrow(/anders/);
  });

  it('Images: Community mit latest, Business mit beta in der privaten Organisation', () => {
    expect(imageTags('community', 'v1.3.1')).toEqual(['1.3.1', 'latest']);
    expect(imageTags('beta', 'v1.3.2-beta.1')).toEqual(['1.3.2-beta.1', 'beta']);
    expect(imageTags('business', 'v1.3.2')).toEqual(['1.3.2', 'latest']);
    expect(businessOwner({ MODULSTACK_BUSINESS_OWNER: 'Privat-Org' })).toBe('privat-org');
    expect(() => businessOwner({})).toThrow(/MODULSTACK_BUSINESS_OWNER/);
    expect(() => businessOwner({ MODULSTACK_BUSINESS_OWNER: 'a/b' })).toThrow(/MODULSTACK_BUSINESS_OWNER/);
  });

  it('erkennt die Schlüssel, die Releases signieren dürfen', () => {
    const text = [
      '# Kommentar mit namespaces="websuite-release"',
      'katalog namespaces="modulstack-katalog" ssh-ed25519 AAAA',
      'release namespaces="modulstack-katalog,websuite-release" ssh-ed25519 BBBB',
      '',
      'fast namespaces="websuite-release-alt" ssh-ed25519 CCCC'
    ].join('\n');
    expect(RELEASE_NAMESPACE).toBe('websuite-release');
    expect(releaseSigners(text)).toEqual(['release namespaces="modulstack-katalog,websuite-release" ssh-ed25519 BBBB']);
    expect(releaseSigners('# nur Kommentare\n')).toEqual([]);
  });
});

describe('Kopie des Core', () => {
  const entry = (path: string) => ({ mode: '100644', type: 'blob', sha: path, path });

  it('lässt die WebSuite weg und nimmt den Starter als Produkt', () => {
    const paths = coreEntries(['core/core.json', 'core/starter/product.json', 'core/README.md', 'modules/crm/module.json',
      'products/websuite/product.json', 'docs/index.md', 'docs/module/crm/index.md', 'docs/websuite/beta.md',
      'README.md', 'get.sh', 'package.json', 'src/app.html'].map(entry)).map((e) => e.path);
    expect(paths.sort()).toEqual(['README.md', 'core/README.md', 'core/core.json', 'core/starter/product.json', 'docs/index.md',
      'package.json', 'products/starter/product.json', 'src/app.html']);
    // Die README des Core kommt an die Wurzel, mit demselben Inhalt.
    expect(coreEntries([entry('core/README.md')]).find((e) => e.path === 'README.md')?.sha).toBe('core/README.md');
    // Die Rechtstexte der WebSuite (Marke, Partner) fehlen, der Core bringt eigene ohne Marke.
    const legal = coreEntries(['licenses/TRADEMARKS.md', 'licenses/COMMERCIAL-LICENSING.md', 'licenses/ADDITIONAL-TERMS.md',
      'COPYRIGHT.md', 'LICENSE', 'SECURITY.md', 'core/legal/COPYRIGHT.md', 'core/legal/ADDITIONAL-TERMS.md', 'core/legal/SECURITY.md',
      'core/CONTRIBUTING.md'].map(entry));
    expect(legal.map((e) => e.path).filter((p) => !p.startsWith('core/')).sort())
      .toEqual(['CONTRIBUTING.md', 'COPYRIGHT.md', 'LICENSE', 'SECURITY.md', 'licenses/ADDITIONAL-TERMS.md']);
    expect(legal.find((e) => e.path === 'COPYRIGHT.md')?.sha).toBe('core/legal/COPYRIGHT.md');
    // Die Meldestelle für Lücken nennt nur den Core, nicht die Module der WebSuite.
    expect(legal.find((e) => e.path === 'SECURITY.md')?.sha).toBe('core/legal/SECURITY.md');
    // Keine Workflows: die Kopie stellt nur den Code bereit.
    expect(coreEntries([entry('.forgejo/workflows/sicherheit.yml'), entry('.githooks/pre-commit')]).map((e) => e.path)).toEqual(['.githooks/pre-commit']);
    // Was nur so ähnlich heißt, bleibt.
    expect(coreEntries([entry('modules.ts'), entry('docs/modules.md')]).map((e) => e.path)).toEqual(['modules.ts', 'docs/modules.md']);
  });

  it('liegt neben dem öffentlichen Repository der WebSuite', () => {
    expect(coreRepo('https://forgejo.bit-tag.com/websuite-io/websuite.git')).toBe('https://forgejo.bit-tag.com/websuite-io/modulstack.git');
    expect(coreRepo('https://forgejo.bit-tag.com/websuite-io/websuite')).toBe('https://forgejo.bit-tag.com/websuite-io/modulstack.git');
    expect(coreRepo('x', 'https://h/o/core.git')).toBe('https://h/o/core.git');
    // Business: privat bei den Business-Images, ohne Zugangsdaten aus der Adresse von origin.
    process.env.MODULSTACK_BUSINESS_OWNER = 'privat';
    expect(businessCoreRepo('https://nutzer:geheim@forgejo.example/websuite-io/websuite-dev.git'))
      .toBe('https://forgejo.example/privat/modulstack.git');
    expect(businessCoreRepo('x', 'https://h/o/b.git')).toBe('https://h/o/b.git');
  });

  it('nimmt die neueste fertige Version', () => {
    expect(newestVersion(['v1.3.9', 'v1.3.10', 'v1.3.10-beta.2', 'v1.2.0'])).toBe('v1.3.10');
    expect(newestVersion(['v1.3.1-beta.1'])).toBeUndefined();
    // Sicherheitsupdate mit vierter Stelle (Wartungslinien): neuer als v1.3.2, älter als v1.3.3.
    expect(newestVersion(['v1.3.2', 'v1.3.2.1', 'v1.3.2.1-beta.1'])).toBe('v1.3.2.1');
    expect(newestVersion(['v1.3.2.1', 'v1.3.3', 'v1.3.2.10'])).toBe('v1.3.3');
    expect(newestVersion(['v1.3.2.2', 'v1.3.2.10'])).toBe('v1.3.2.10');
    expect(newestVersion(['v1.3.2.1.1'])).toBeUndefined();
    // Die Folge einer Version mit vierter Stelle: Beta und fertige Fassung.
    expect(nextBetaTag('1.3.2.1', ['v1.3.2'])).toBe('v1.3.2.1-beta.1');
    expect(stableTags('1.3.2.1', ['v1.3.2', 'v1.3.2.1-beta.1'])).toEqual({ from: 'v1.3.2.1-beta.1', tag: 'v1.3.2.1' });
  });
});

describe('release.txt im Paket', () => {
  it('nennt den Baum des Codes - nur einen gültigen', () => {
    expect(releaseText('a'.repeat(40))).toBe(`tree ${'a'.repeat(40)}\n`);
    expect(() => releaseText('HEAD')).toThrow(/Kein Baum/);
    expect(() => releaseText(`${'a'.repeat(40)}\ntree evil`)).toThrow(/Kein Baum/);
  });
});

describe('Image der WebSuite', () => {
  const websuite = existsSync('products/websuite/product.json');

  it.runIf(websuite)('holt die Sicherheitsupdates von Debian in der letzten Stufe', () => {
    // v1.3.2: zlib1g im Basis-Image hatte eine Lücke (HIGH), Debian hatte die Korrektur schon - ohne upgrade blieb sie drin.
    const recipe = readFileSync(IMAGE_RECIPE, 'utf8');
    const final = recipe.slice(recipe.lastIndexOf('\nFROM '));
    expect(final).toMatch(/FROM python:\S+ AS final/);
    expect(final).toMatch(/apt-get update[^\n]*--error-on=any[^\n]*\\\n\s*&& apt-get upgrade -y/);
    // Jedes apt-get update im Rezept bricht ab, wenn die Paketlisten nicht laden - nie still mit altem Stand weiter.
    for (const line of recipe.split('\n').filter((l) => l.includes('apt-get update'))) expect(line).toContain('--error-on=any');
    // Debian über https - Port 80 setzte im Netz von Docker aus.
    expect(recipe.match(/apt-get update/g)?.length).toBe(recipe.match(/sed -i 's\|http:\/\/deb\.debian\.org\|https:\/\/deb\.debian\.org\|g'/g)?.length);
  });
});
