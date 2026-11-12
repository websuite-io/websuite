import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { LIMITS, SCHEMA_VERSION, newBlock, plainText, readonlyVersion, upgrade, withNewIds } from './schema.ts';
import { toShorthand, toSpans } from './inline.ts';

describe('Blockeditor: Format (Core 1.3.11)', () => {
  it('hat dieselben Grenzen wie der Server', () => {
    const python = readFileSync(new URL('../../backend/platform/blockdoc.py', import.meta.url), 'utf8');
    const block = /LIMITS = \{([\s\S]*?)\}/.exec(python)?.[1] ?? '';
    const server = Object.fromEntries(
      [...block.matchAll(/"(\w+)": ([\d_ *]+),/g)].map(([, key, value]) => [key, value.replaceAll('_', '').split('*').reduce((a, b) => a * Number(b.trim()), 1)])
    );
    expect(server).toEqual(LIMITS);
    expect(python).toContain(`SCHEMA_VERSION = ${SCHEMA_VERSION}`);
  });

  it('hebt beim Laden an: Text als Zeichenkette, fehlende und doppelte Kennungen', () => {
    const doc = upgrade({
      schemaVersion: 1,
      content: [{ id: 'a', type: 'paragraph', text: 'Hallo' }, { id: 'a', type: 'divider' }, { type: 'todo' }, 'kaputt']
    });
    expect(doc.content).toHaveLength(3);
    expect(doc.content[0]).toEqual({ id: 'a', type: 'paragraph', text: [{ text: 'Hallo' }] });
    expect(new Set(doc.content.map((b) => b.id)).size).toBe(3);
    expect(upgrade(null).content).toEqual([]);
  });

  it('öffnet eine neuere Fassung nur zum Lesen', () => {
    expect(readonlyVersion({ schemaVersion: SCHEMA_VERSION + 1 })).toBe(true);
    expect(upgrade({ schemaVersion: SCHEMA_VERSION + 1, content: [] }).schemaVersion).toBe(SCHEMA_VERSION + 1);
    expect(readonlyVersion({ schemaVersion: SCHEMA_VERSION })).toBe(false);
  });

  it('gibt Kopien neue Kennungen und Text ohne Auszeichnung', () => {
    const block = newBlock('paragraph', undefined, [{ text: 'a' }]);
    const [copy] = withNewIds([block]);
    expect(copy.id).not.toBe(block.id);
    expect(copy.text).toEqual(block.text);
    expect(
      plainText({
        schemaVersion: 1,
        content: [block, { id: 'i', type: 'image', attrs: { alt: 'Bild' } }, { id: 'd', type: 'divider' }]
      })
    ).toBe('a\nBild');
  });
});

describe('Blockeditor: kurze Schreibweise', () => {
  it('liest fett, kursiv, Code und Links', () => {
    expect(toSpans('Siehe **das [Handbuch](https://example.org)** und *bald* `x*y`')).toEqual([
      { text: 'Siehe ' },
      { text: 'das ', marks: ['bold'] },
      { text: 'Handbuch', marks: ['bold', 'link'], href: 'https://example.org/' },
      { text: ' und ' },
      { text: 'bald', marks: ['italic'] },
      { text: ' ' },
      { text: 'x*y', marks: ['code'] }
    ]);
  });

  it('lässt einen Link, der nicht darf, als Text', () => {
    expect(toSpans('[klick](javascript:alert(1))')).toEqual([{ text: '[klick](javascript:alert(1))' }]);
  });

  it('nimmt einzelne Sternchen und Geschütztes wörtlich', () => {
    expect(toSpans('2 * 3 = 6')).toEqual([{ text: '2 * 3 = 6' }]);
    expect(toSpans('\\*nicht kursiv\\*')).toEqual([{ text: '*nicht kursiv*' }]);
  });

  it('kommt hin und zurück zum selben Ergebnis', () => {
    const cases = [
      [{ text: 'a', marks: ['bold'] }, { text: 'b', marks: ['bold', 'italic'] }],
      [{ text: 'x' }, { text: 'Link', marks: ['link'], href: 'https://example.org/' }, { text: ' [kein] *Stern* \\' }],
      [{ text: 'fett und code', marks: ['bold', 'code'] }],
      [{ text: 'a`b', marks: ['code'] }]
    ] as const;
    for (const spans of cases) {
      const expected = spans.map((s) => ({ ...s })).map((s) => (s.text === 'a`b' ? { text: 'a`b' } : s));
      expect(toSpans(toShorthand(spans as never))).toEqual(expected);
    }
  });
});
