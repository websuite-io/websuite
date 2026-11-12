import { describe, expect, it } from 'vitest';
import { BlockRegistryError, blockForFile, blockKey, collectBlocks, createBlock, hasText, matchBlocks, offeredBlocks } from './blocks.ts';
import { History, MAX_STEPS } from './history.ts';
import { shorthandOffset } from './inline.ts';
import { changeType, insertAfter, insertAt, listNumber, mergeBackward, move, split } from './ops.ts';
import { LIMITS, spansText, type Block, type BlockDoc } from './schema.ts';

const p = (id: string, text: string, type = 'paragraph'): Block => ({ id, type, text: text ? [{ text }] : [] });
const doc = (...content: Block[]): BlockDoc => ({ schemaVersion: 1, content });
const types = (d: BlockDoc) => d.content.map((b) => b.type);
const texts = (d: BlockDoc) => d.content.map((b) => (b.text ?? []).map((s) => s.text).join(''));
const blocks = collectBlocks([]);
const textual = (type: string) => hasText(blocks, type);

describe('Blockeditor: Operationen', () => {
  it('Enter teilt den Block; Listen schreiben sich fort', () => {
    const { doc: d, focus } = split(doc(p('a', 'Hallo Welt')), 'a', [{ text: 'Hallo' }], [{ text: ' Welt' }]);
    expect(texts(d)).toEqual(['Hallo', ' Welt']);
    expect(focus).toBe(d.content[1].id);
    const list = split(doc(p('a', 'eins', 'todo')), 'a', [{ text: 'eins' }], []).doc;
    expect(types(list)).toEqual(['todo', 'todo']);
    expect(list.content[1].attrs).toEqual({ checked: false });
  });

  it('Enter in einem leeren Listenpunkt beendet die Liste', () => {
    const { doc: d } = split(doc(p('a', 'eins', 'bullet'), p('b', '', 'bullet')), 'b', [], []);
    expect(types(d)).toEqual(['bullet', 'paragraph']);
  });

  it('Backspace am Anfang hängt an den vorigen Block, mit dem Cursor an der Naht', () => {
    const result = mergeBackward(doc(p('a', 'Hallo'), p('b', ' Welt')), 'b', textual);
    expect(texts(result!.doc)).toEqual(['Hallo Welt']);
    expect(result).toMatchObject({ focus: 'a', offset: 5 });
    expect(mergeBackward(doc(p('a', 'x')), 'a', textual)).toBeNull();
    const afterDivider = mergeBackward(doc({ id: 'd', type: 'divider' }, p('b', '')), 'b', textual);
    expect(types(afterDivider!.doc)).toEqual(['divider']);
    expect(mergeBackward(doc({ id: 'd', type: 'divider' }, p('b', 'Text')), 'b', textual)).toBeNull();
  });

  it('verschiebt, ändert die Art und zählt Listen', () => {
    const d = doc(p('a', '1', 'numbered'), p('b', '2', 'numbered'), p('c', 'x'), p('d', '1', 'numbered'));
    expect(listNumber(d, 1)).toBe(2);
    expect(listNumber(d, 3)).toBe(1);
    expect(texts(move(d, 0, 2))).toEqual(['2', 'x', '1', '1']);
    expect(changeType(d, 'c', 'heading', { level: 2 }).content[2]).toEqual({ id: 'c', type: 'heading', attrs: { level: 2 }, text: [{ text: 'x' }] });
  });

  it('fügt über der Grenze nichts mehr ein', () => {
    const full = doc(...Array.from({ length: LIMITS.blocks }, (_, i) => p(`b${i}`, '')));
    expect(insertAfter(full, null, p('neu', ''))).toBe(full);
    expect(split(full, 'b0', [], [{ text: 'x' }]).doc).toBe(full);
  });
});

describe('Blockeditor: Rückgängig', () => {
  it('fasst Tippen in einem Block zusammen und bringt den Cursor zurück', () => {
    const h = new History();
    const v0 = doc(p('a', ''));
    h.record(v0, { id: 'a', offset: 0 }, 'a', 0);
    h.record(doc(p('a', 'H')), { id: 'a', offset: 1 }, 'a', 300);
    h.record(doc(p('a', 'Ha')), { id: 'a', offset: 2 }, 'a', 600);
    const step = h.undo(doc(p('a', 'Hal')), { id: 'a', offset: 3 });
    expect(step).toEqual({ doc: v0, caret: { id: 'a', offset: 0 } });
    expect(h.canUndo).toBe(false);
    expect(h.redo(v0, null)?.doc).toEqual(doc(p('a', 'Hal')));
  });

  it('trennt Schritte nach einer Pause, anderen Blöcken und Strukturänderungen', () => {
    const h = new History();
    h.record(doc(), null, 'a', 0);
    h.record(doc(), null, 'a', 5000);
    h.record(doc(), null, 'b', 5100);
    h.record(doc(), null, null, 5200);
    h.record(doc(), null, null, 5300);
    let n = 0;
    while (h.undo(doc(), null)) n++;
    expect(n).toBe(5);
  });

  it('hat eine Obergrenze und vergisst Wiederholen nach neuer Änderung', () => {
    const h = new History();
    for (let i = 0; i < MAX_STEPS + 20; i++) h.record(doc(), null);
    let n = 0;
    while (h.undo(doc(), null)) n++;
    expect(n).toBe(MAX_STEPS);
    h.record(doc(), null);
    expect(h.canRedo).toBe(false);
  });
});

describe('Blockeditor: Registry', () => {
  const quiz = { type: 'learn.quiz', title: 'learn.block.quiz', icon: 'Star' as const, category: 'other' as const };

  it('nimmt Blöcke der Module mit Präfix, laut bei doppelten oder ohne Präfix', () => {
    expect(collectBlocks([{ id: 'learn', blocks: [quiz] }]).at(-1)).toMatchObject({ type: 'learn.quiz', module: 'learn' });
    expect(() => collectBlocks([{ id: 'tickets', blocks: [quiz] }])).toThrow(BlockRegistryError);
    expect(() => collectBlocks([{ id: 'learn', blocks: [quiz, quiz] }])).toThrow(BlockRegistryError);
    expect(() => collectBlocks([{ id: 'x', blocks: [{ ...quiz, type: 'paragraph' }] }])).toThrow(BlockRegistryError);
  });

  it('sucht im /-Menü nach Titel, Suchwort und Art', () => {
    const t = (key: string) => ({ 'editor.block.todo': 'Checkliste', 'editor.kw.todo': 'todo aufgabe' })[key] ?? key;
    expect(matchBlocks(blocks, 'todo', t).map((b) => b.type)).toEqual(['todo']);
    expect(matchBlocks(blocks, 'check', t).map((b) => b.type)).toEqual(['todo']);
    expect(matchBlocks(blocks, '', t, ['paragraph', 'divider']).map((b) => b.type)).toEqual(['paragraph', 'divider']);
  });
});

describe('Blockeditor: Klick in die Vorschau', () => {
  const spans = [
    { text: 'Ein ' },
    { text: 'fett', marks: ['bold' as const] },
    { text: ' und ' },
    { text: 'Link', marks: ['link' as const], href: 'https://example.org/' },
    { text: ' a*b' }
  ];
  // Kurz: "Ein **fett** und [Link](https://example.org/) a\\*b"

  it('setzt den Cursor an dieselbe Stelle in der kurzen Schreibweise', () => {
    expect(spansText(spans)).toBe('Ein fett und Link a*b');
    expect(shorthandOffset(spans, 0)).toBe(0);
    expect(shorthandOffset(spans, 2)).toBe(2);
    expect(shorthandOffset(spans, 6)).toBe(8); // "Ein **fe|tt**"
    expect(shorthandOffset(spans, 15)).toBe(20); // "[Li|nk]"
    expect(shorthandOffset(spans, 20)).toBe(49); // hinter dem geschützten Stern
  });

  it('bleibt in den Grenzen', () => {
    expect(shorthandOffset(spans, -3)).toBe(0);
    expect(shorthandOffset(spans, 999)).toBe('Ein **fett** und [Link](https://example.org/) a\\*b'.length);
    expect(shorthandOffset([], 4)).toBe(0);
  });
});

describe('Blockeditor: Palette und Medien', () => {
  it('fügt an einer Stelle ein, nie über die Grenze', () => {
    const d = insertAt(doc(p('a', 'eins'), p('b', 'zwei')), 1, [p('x', 'neu')]);
    expect(texts(d)).toEqual(['eins', 'neu', 'zwei']);
    expect(texts(insertAt(d, 99, [p('y', 'ende')])).at(-1)).toBe('ende');
    const full = doc(...Array.from({ length: LIMITS.blocks - 1 }, (_, i) => p(`b${i}`, '')));
    expect(insertAt(full, 0, [p('x', ''), p('y', '')]).content.length).toBe(LIMITS.blocks);
    expect(insertAt(insertAt(full, 0, [p('x', '')]), 0, [p('y', '')]).content.length).toBe(LIMITS.blocks);
  });

  it('bietet Medien nur mit Ablage an, Palette und Menü gleich', () => {
    expect(offeredBlocks(blocks, undefined, false).some((b) => b.type === 'image')).toBe(false);
    expect(offeredBlocks(blocks, undefined, true).filter((b) => b.category === 'media').map((b) => b.type)).toEqual(['image', 'video', 'audio', 'file']);
    expect(offeredBlocks(blocks, ['paragraph', 'image'], true).map((b) => b.type)).toEqual(['paragraph', 'image']);
  });

  it('jeder Eintrag hat eine eigene Kennung zum Ziehen', () => {
    const keys = blocks.map(blockKey);
    expect(new Set(keys).size).toBe(keys.length);
  });

  it('eine hineingezogene Datei wird der passende Medienblock', () => {
    expect(blockForFile(blocks, 'image/png')?.type).toBe('image');
    expect(blockForFile(blocks, 'video/mp4')?.type).toBe('video');
    expect(blockForFile(blocks, 'audio/mpeg')?.type).toBe('audio');
    expect(blockForFile(blocks, 'application/pdf')?.type).toBe('file');
    expect(blockForFile(blocks, '')?.type).toBe('file');
    expect(blockForFile(blocks.filter((b) => b.type !== 'image'), 'image/png')?.type).toBe('file');
  });

  it('neue Blöcke ohne Text haben keine Abschnitte', () => {
    const image = createBlock(blocks.find((b) => b.type === 'image')!);
    expect(image).toMatchObject({ type: 'image', attrs: { media: null, alt: '' } });
    expect('text' in image).toBe(false);
    expect(createBlock(blocks[0]).text).toEqual([]);
  });
});
