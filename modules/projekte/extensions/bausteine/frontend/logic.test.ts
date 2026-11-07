import { describe, expect, it } from 'vitest';
import {
  DEFAULT_SECTION, backPath, choicesFrom, cleanAnswers, missingRequired, moveQuestion, moveTo, parseInline, parseMarkdown, progress, stateOf,
  withSections, type Question
} from './logic';

describe('parseMarkdown - „So erstellst du das“ ohne HTML', () => {
  it('Überschriften, Absätze, Listen', () => {
    const blocks = parseMarkdown('## Schritte\n\n1. Interview\n2. Entwurf\n\nDanach:\n- prüfen\n- freigeben');
    expect(blocks.map((b) => b.type)).toEqual(['heading', 'list', 'paragraph', 'list']);
    expect(blocks[1]).toMatchObject({ type: 'list', ordered: true });
    expect(blocks[3]).toMatchObject({ type: 'list', ordered: false });
  });

  it('rohes HTML bleibt Text', () => {
    const [block] = parseMarkdown('<img src=x onerror=alert(1)> <b>fett</b>');
    expect(block).toEqual({ type: 'paragraph', inline: [{ type: 'text', text: '<img src=x onerror=alert(1)> <b>fett</b>' }] });
  });

  it('Links nur über safeHref', () => {
    const parts = parseInline('[gut](https://example.org) und [böse](javascript:alert(1))');
    expect(parts[0]).toEqual({ type: 'link', text: 'gut', href: 'https://example.org/' });
    const bad = parts.find((p) => p.type === 'link' && p.text === 'böse');
    expect(bad && bad.type === 'link' ? bad.href : 'x').toBeUndefined();
  });

  it('fett, kursiv, Code', () => {
    expect(parseInline('**a** *b* `c`').filter((p) => p.type !== 'text').map((p) => p.type)).toEqual(['strong', 'em', 'code']);
  });
});

describe('Stand und Fragen', () => {
  it('stateOf wie am Server', () => {
    const today = new Date('2026-10-30T12:00:00Z');
    expect(stateOf(null, today)).toBe('missing');
    expect(stateOf({ status: 'draft', valid_until: null }, today)).toBe('draft');
    expect(stateOf({ status: 'done', valid_until: '2026-10-29' }, today)).toBe('stale');
    expect(stateOf({ status: 'done', valid_until: '2026-10-30' }, today)).toBe('ready');
    expect(stateOf({ status: 'done', valid_until: null }, today)).toBe('ready');
  });

  it('Pflichtfragen ohne Antwort, Dateien zählen über ihre Frage', () => {
    const questions: Question[] = [
      { id: 'a', label: 'Kern', kind: 'long', required: true, help: '' },
      { id: 'b', label: 'Logo', kind: 'file', required: true, help: '' },
      { id: 'c', label: 'Frei', kind: 'text', required: false, help: '' }
    ];
    expect(missingRequired(questions, { a: '  ' }, new Set())).toEqual(['Kern', 'Logo']);
    expect(missingRequired(questions, { a: 'x' }, new Set(['b']))).toEqual([]);
  });

  it('Auswahl je Zeile, ohne leere und doppelte', () => {
    expect(choicesFrom('locker\n\n seriös \nlocker')).toEqual(['locker', 'seriös']);
  });
});

describe('Bereiche, Listen, Fortschritt', () => {
  const q = (id: string, section?: string, extra: Partial<Question> = {}): Question => ({ id, label: id.toUpperCase(), kind: 'text', required: false, help: '', section, ...extra });

  it('ältere Art ohne Bereiche - ein Bereich ohne Namen wie am Server', () => {
    const { questions, sections } = withSections([q('a'), q('b')], []);
    expect(sections).toEqual([{ id: DEFAULT_SECTION, label: '', help: '' }]);
    expect(questions.map((x) => x.section)).toEqual([DEFAULT_SECTION, DEFAULT_SECTION]);
  });

  it('unbekannter Bereich ist der erste, Reihenfolge nach Bereichen', () => {
    const sections = [{ id: 'zg', label: 'Zielgruppe', help: '' }, { id: 'pos', label: 'Positionierung', help: '' }];
    const { questions } = withSections([q('a', 'pos'), q('b', 'weg'), q('c', 'zg')], sections);
    expect(questions.map((x) => `${x.id}:${x.section}`)).toEqual(['b:zg', 'c:zg', 'a:pos']);
  });

  it('Frage im Bereich verschieben und in einen anderen', () => {
    const sections = [{ id: 's1', label: '1', help: '' }, { id: 's2', label: '2', help: '' }];
    const list = [q('a', 's1'), q('b', 's1'), q('c', 's2')];
    expect(moveQuestion(list, sections, 'b', { index: 0 }).map((x) => x.id)).toEqual(['b', 'a', 'c']);
    const moved = moveQuestion(list, sections, 'a', { section: 's2' });
    expect(moved.map((x) => `${x.id}:${x.section}`)).toEqual(['b:s1', 'c:s2', 'a:s2']);
    expect(moveTo(['x', 'y', 'z'], 0, 2)).toEqual(['y', 'z', 'x']);
  });

  it('Listen: beantwortet mit einem Eintrag, leere fallen beim Speichern weg', () => {
    const list = [q('p', 's', { kind: 'list', required: true }), q('k', 's', { required: true }), q('f', 's', { kind: 'file' })];
    expect(progress(list, { p: [' ', ''], k: 'x' }, new Set())).toEqual({ done: 1, total: 2 });
    expect(missingRequired(list, { p: ['Petra'], k: '' }, new Set())).toEqual(['K']);
    expect(cleanAnswers(list, { p: [' Petra ', ''], k: '  ', f: 'nie' })).toEqual({ p: ['Petra'] });
  });

  it('Zurück nur innerhalb der App', () => {
    expect(backPath('/crm/organisation/1')).toBe('/crm/organisation/1');
    expect(backPath('//boese.example')).toBe('/projekte/bausteine');
    expect(backPath('https://boese.example')).toBe('/projekte/bausteine');
    expect(backPath('/\\boese.example')).toBe('/projekte/bausteine');
    expect(backPath(null)).toBe('/projekte/bausteine');
  });
});
