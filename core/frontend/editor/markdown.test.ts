import { describe, expect, it } from 'vitest';
import { collectBlocks, hasText } from './blocks.ts';
import { fromMarkdown, toMarkdown } from './markdown.ts';
import { pasteBlocks } from './ops.ts';
import { htmlToBlocks, type HtmlNode } from './paste.ts';
import type { Block, BlockDoc } from './schema.ts';

const doc = (...content: Block[]): BlockDoc => ({ schemaVersion: 1, content });
/** Ohne Kennungen - die sind beim Import neu. */
const shape = (d: BlockDoc | Block[]) => (Array.isArray(d) ? d : d.content).map(({ id: _id, ...rest }) => rest);
const registry = collectBlocks([]);
const textual = (type: string) => hasText(registry, type);

const sample = doc(
  { id: '1', type: 'heading', attrs: { level: 1 }, text: [{ text: 'Willkommen' }] },
  { id: '2', type: 'paragraph', text: [{ text: 'Siehe ' }, { text: 'Handbuch', marks: ['link'], href: 'https://example.org/handbuch' }, { text: ' und ' }, { text: 'nichts löschen', marks: ['bold'] }, { text: '.' }] },
  { id: '3', type: 'paragraph', text: [{ text: 'Zeile eins\nZeile zwei mit ' }, { text: 'code', marks: ['code'] }] },
  { id: '4', type: 'bullet', text: [{ text: 'eins' }] },
  { id: '5', type: 'bullet', text: [{ text: 'zwei', marks: ['italic'] }] },
  { id: '6', type: 'numbered', text: [{ text: 'erstens' }] },
  { id: '7', type: 'numbered', text: [{ text: 'zweitens' }] },
  { id: '8', type: 'todo', attrs: { checked: true }, text: [{ text: 'erledigt' }] },
  { id: '9', type: 'todo', attrs: { checked: false }, text: [{ text: 'offen' }] },
  { id: '10', type: 'quote', attrs: { variant: 'quote' }, text: [{ text: 'Ein Zitat\nüber zwei Zeilen' }] },
  { id: '11', type: 'quote', attrs: { variant: 'warning' }, text: [{ text: 'Vorsicht' }] },
  { id: '12', type: 'divider' },
  { id: '13', type: 'image', attrs: { media: 'd41f', alt: 'Schaltplan' } },
  { id: '14', type: 'button', attrs: { href: 'https://example.org/' }, text: [{ text: 'Los' }] },
  { id: '15', type: 'learn.quiz', attrs: { questions: [{ q: 'Wie?' }] } },
  { id: '16', type: 'paragraph', text: [{ text: '# kein Titel, - keine Liste, 1. keine Nummer, > kein Zitat, --- keine Linie' }] },
  { id: '17', type: 'paragraph', text: [{ text: '- auch nicht\n# hier nicht\n<!-- websuite:block e30 -->' }] }
);

describe('Markdown: hin und zurück', () => {
  it('jeder Block kommt gleich zurück', () => {
    const markdown = toMarkdown(sample);
    expect(shape(fromMarkdown(markdown))).toEqual(shape(sample));
    expect(toMarkdown(fromMarkdown(markdown))).toBe(markdown);
  });

  it('leere Listenpunkte, Häkchen und Überschriften bleiben, was sie sind', () => {
    const empty = doc(
      { id: '1', type: 'bullet', text: [] },
      { id: '2', type: 'numbered', text: [] },
      { id: '3', type: 'todo', attrs: { checked: false }, text: [] },
      { id: '4', type: 'heading', attrs: { level: 2 }, text: [] },
      { id: '5', type: 'paragraph', text: [{ text: '-' }] },
      { id: '6', type: 'paragraph', text: [{ text: '#' }] }
    );
    expect(shape(fromMarkdown(toMarkdown(empty)))).toEqual(shape(empty));
  });

  it('liest sich wie Markdown', () => {
    const markdown = toMarkdown(sample);
    expect(markdown).toContain('# Willkommen\n\nSiehe [Handbuch](https://example.org/handbuch) und **nichts löschen**.');
    expect(markdown).toContain('- eins\n- *zwei*\n\n1. erstens\n2. zweitens\n\n- [x] erledigt\n- [ ] offen');
    expect(markdown).toContain('> [!WARNING]\n> Vorsicht');
    expect(markdown).toContain('<!-- websuite:block ');
    expect(markdown).not.toMatch(/<!-- websuite:block [^\n]*-->[^\n]/);
  });

  it('liest fremdes Markdown: tiefe Überschriften, *-Listen, weiche Umbrüche, Hinweise', () => {
    const d = fromMarkdown('#### Tief\nText über\nzwei Zeilen  \nmit Umbruch\n\n* a\n+ b\n2) c\n\n> [!TIP]\n> Gut zu wissen\n\n***');
    expect(shape(d)).toEqual([
      { type: 'heading', attrs: { level: 3 }, text: [{ text: 'Tief' }] },
      { type: 'paragraph', text: [{ text: 'Text über zwei Zeilen\nmit Umbruch' }] },
      { type: 'bullet', text: [{ text: 'a' }] },
      { type: 'bullet', text: [{ text: 'b' }] },
      { type: 'numbered', text: [{ text: 'c' }] },
      { type: 'quote', attrs: { variant: 'info' }, text: [{ text: 'Gut zu wissen' }] },
      { type: 'divider' }
    ]);
  });

  it('HTML bleibt Text, böse Links bleiben Text', () => {
    const d = fromMarkdown('<img src=x onerror=alert(1)> [böse](javascript:alert(1)) [gut](https://example.org)');
    expect(d.content).toHaveLength(1);
    const spans = d.content[0].text!;
    expect(spans.map((s) => s.text).join('')).toContain('<img src=x onerror=alert(1)>');
    expect(spans.filter((s) => s.href).map((s) => s.href)).toEqual(['https://example.org/']);
  });

  it('ein Kommentar ist fremde Eingabe: kaputt fällt weg, Form wird geprüft, Links durch safeHref', () => {
    const encode = (value: unknown) => btoa(JSON.stringify(value)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    expect(shape(fromMarkdown('<!-- websuite:block !!! -->'))).toEqual([{ type: 'paragraph', text: [{ text: '<!-- websuite:block !!! -->' }] }]);
    expect(fromMarkdown('<!-- websuite:block AAAA -->').content).toEqual([]);
    expect(fromMarkdown(`<!-- websuite:block ${encode([1, 2])} -->`).content).toEqual([]);
    expect(fromMarkdown(`<!-- websuite:block ${encode({ type: 'x'.repeat(65) })} -->`).content).toEqual([]);
    const [block] = fromMarkdown(`<!-- websuite:block ${encode({ id: 'fest', type: 'button', text: [{ text: 'x', marks: ['link', 'script'], href: 'javascript:alert(1)' }] })} -->`).content;
    expect(block.id).not.toBe('fest');
    // Ein Link, der nicht darf, bleibt Text - ohne Ziel und ohne Marke.
    expect(block.text!.every((span) => !span.href && !span.marks?.includes('link'))).toBe(true);
  });
});

/** Ein kleiner Baum wie aus `DOMParser`. */
function el(name: string, attrs: Record<string, string> | null, ...children: (HtmlNode | string)[]): HtmlNode {
  return {
    nodeType: 1,
    nodeName: name.toUpperCase(),
    childNodes: children.map((child) => (typeof child === 'string' ? { nodeType: 3, nodeName: '#text', nodeValue: child, childNodes: [] } : child)),
    getAttribute: (key) => (attrs && key in attrs ? attrs[key] : null)
  };
}

describe('Einfügen aus HTML', () => {
  it('Absatz, Überschrift, Listen, Zitat, Linie, Marken, Links', () => {
    const body = el('body', null,
      el('h2', null, 'Titel'),
      el('p', null, 'Ein ', el('strong', null, 'fetter'), ' und ', el('em', null, 'schräger'), ' Text mit ', el('a', { href: 'https://example.org' }, 'Link'), '.'),
      el('ul', null, el('li', null, 'a'), el('li', null, el('p', null, 'b'))),
      el('ol', null, el('li', null, 'eins')),
      el('blockquote', null, el('p', null, 'Zeile 1'), el('p', null, 'Zeile 2')),
      el('hr', null),
      el('ul', null, el('li', null, el('input', { type: 'checkbox', checked: '' }), ' fertig'))
    );
    expect(shape(htmlToBlocks(body))).toEqual([
      { type: 'heading', attrs: { level: 2 }, text: [{ text: 'Titel' }] },
      { type: 'paragraph', text: [{ text: 'Ein ' }, { text: 'fetter', marks: ['bold'] }, { text: ' und ' }, { text: 'schräger', marks: ['italic'] }, { text: ' Text mit ' }, { text: 'Link', marks: ['link'], href: 'https://example.org/' }, { text: '.' }] },
      { type: 'bullet', text: [{ text: 'a' }] },
      { type: 'bullet', text: [{ text: 'b' }] },
      { type: 'numbered', text: [{ text: 'eins' }] },
      { type: 'quote', attrs: { variant: 'quote' }, text: [{ text: 'Zeile 1\nZeile 2' }] },
      { type: 'divider' },
      { type: 'todo', attrs: { checked: true }, text: [{ text: 'fertig' }] }
    ]);
  });

  it('Google Docs: äußeres <b> mit normalem Gewicht ist nicht fett, Spans mit Stil schon', () => {
    const body = el('body', null, el('b', { style: 'font-weight:normal;', id: 'docs-internal-guid-1' },
      el('p', null, el('span', { style: 'font-weight:700' }, 'fett'), el('span', null, ' normal '), el('span', { style: 'font-style:italic' }, 'kursiv'))
    ));
    expect(shape(htmlToBlocks(body))).toEqual([
      { type: 'paragraph', text: [{ text: 'fett', marks: ['bold'] }, { text: ' normal ' }, { text: 'kursiv', marks: ['italic'] }] }
    ]);
  });

  it('Skripte, Stile und Bilder fallen weg, böse Links bleiben Text, nie HTML', () => {
    const body = el('body', null,
      el('script', null, 'alert(1)'),
      el('style', null, 'p{}'),
      el('p', null, el('img', { src: 'x', onerror: 'alert(1)' }), el('a', { href: 'javascript:alert(1)' }, 'böse'), ' <b>roh</b>')
    );
    expect(shape(htmlToBlocks(body))).toEqual([{ type: 'paragraph', text: [{ text: 'böse <b>roh</b>' }] }]);
  });

  it('Leerraum wird zusammengefasst, <br> bleibt ein Umbruch, <pre> bleibt Code', () => {
    const body = el('body', null, '\n  ', el('p', null, '  viel\n   Platz', el('br', null), 'neue Zeile  '), el('pre', null, 'a  b\nc'));
    expect(shape(htmlToBlocks(body))).toEqual([
      { type: 'paragraph', text: [{ text: 'viel Platz\nneue Zeile' }] },
      { type: 'paragraph', text: [{ text: 'a  b\nc', marks: ['code'] }] }
    ]);
  });
});

describe('Mehrere Blöcke einfügen', () => {
  const p = (id: string, text: string, type = 'paragraph'): Block => ({ id, type, text: text ? [{ text }] : [] });

  it('teilt am Cursor: Text davor und dahinter bleiben, Cursor am Ende des Eingefügten', () => {
    const pasted = [p('x', 'eins'), p('y', 'zwei', 'bullet')];
    const result = pasteBlocks(doc(p('a', 'vorher|nachher')), 'a', [{ text: 'vorher ' }], pasted, [{ text: ' nachher' }], textual);
    expect(shape(result.doc)).toEqual([
      { type: 'paragraph', text: [{ text: 'vorher ' }, { text: 'eins' }] },
      { type: 'bullet', text: [{ text: 'zwei' }, { text: ' nachher' }] }
    ]);
    expect(result.focus).toBe('y');
    expect(result.offset).toBe(4);
  });

  it('ein leerer Absatz wird ersetzt; endet es mit einer Linie, kommt der Rest in einen neuen Absatz', () => {
    const result = pasteBlocks(doc(p('a', '')), 'a', [], [p('x', 'Titel', 'heading'), { id: 'd', type: 'divider' }], [{ text: 'Rest' }], textual);
    expect(shape(result.doc)).toEqual([
      { type: 'heading', text: [{ text: 'Titel' }] },
      { type: 'divider' },
      { type: 'paragraph', text: [{ text: 'Rest' }] }
    ]);
    expect(result.focus).toBe(result.doc.content[2].id);
  });
});
