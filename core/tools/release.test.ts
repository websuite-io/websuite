import { describe, expect, it } from 'vitest';
import { checksumLine, communityReady, communityRepo, nextBetaTag, parseArgs, publicationProblems, stableTags } from './release.mjs';

const TAGS = ['v1.2.0', 'v1.3.0-beta.2', 'v1.3.0-beta.17', 'v1.3.0-beta.9', 'scripts-v0.8.1', 'v1.3.0-beta.x'];

describe('Version freigeben', () => {
  it('liest die Argumente', () => {
    expect(parseArgs(['beta'])).toEqual({ kind: 'beta', push: false, skipChecks: false });
    expect(parseArgs(['stable', '--push', '--skip-checks'])).toEqual({ kind: 'stable', push: true, skipChecks: true });
    expect(() => parseArgs([])).toThrow(/Aufruf/);
    expect(() => parseArgs(['rc'])).toThrow(/Unbekannte Stufe/);
    expect(() => parseArgs(['beta', 'stable'])).toThrow(/Nur eine Stufe/);
    expect(() => parseArgs(['beta', '--force'])).toThrow(/Unbekannte Option/);
  });

  it('zählt die Beta numerisch weiter', () => {
    expect(nextBetaTag('1.3.0', TAGS)).toBe('v1.3.0-beta.18');
    expect(nextBetaTag('1.4.0', TAGS)).toBe('v1.4.0-beta.1');
    expect(() => nextBetaTag('1.2.0', TAGS)).toThrow(/schon ein Release/);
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
});
