import { describe, expect, it } from 'vitest';
import { countHits, fileFamily, fromLocalInput, highlight, rangeStart, rejected, sizeLabel, toLocalInput, toneClass } from './logic';

describe('highlight', () => {
  it('markiert jeden Treffer, ohne auf Gross- und Kleinschreibung zu achten', () => {
    expect(highlight('Angebot und ANGEBOT', 'angebot')).toEqual([
      { text: 'Angebot', hit: true },
      { text: ' und ', hit: false },
      { text: 'ANGEBOT', hit: true }
    ]);
    expect(countHits('aaa', 'a')).toBe(3);
  });

  it('lässt HTML als Text stehen und gibt ohne Suche alles zurück', () => {
    expect(highlight('<b>x</b>', '')).toEqual([{ text: '<b>x</b>', hit: false }]);
    expect(highlight('', 'x')).toEqual([]);
    expect(highlight('<script>', 'script').map((s) => s.text).join('')).toBe('<script>');
  });
});

describe('Hilfen', () => {
  it('Farbe nur aus den fünf Tokens', () => {
    expect(toneClass(3)).toBe('bg-chart-3');
    expect(toneClass(9)).toBe('bg-chart-5');
    expect(toneClass(undefined)).toBe('bg-chart-1');
  });

  it('Grössen lesbar', () => {
    expect(sizeLabel(512)).toBe('512 B');
    expect(sizeLabel(1536)).toBe('2 KB');
    expect(sizeLabel(5 * 1024 * 1024)).toBe('5.0 MB');
  });

  it('Datum hin und zurück', () => {
    const local = toLocalInput(new Date(2026, 9, 28, 9, 5));
    expect(local).toBe('2026-10-28T09:05');
    expect(new Date(fromLocalInput(local)).getHours()).toBe(9);
    expect(fromLocalInput('kaputt')).toBe('');
    expect(rangeStart(null)).toBe('');
    expect(rangeStart(7, new Date(2026, 9, 28, 12))).toBe('2026-10-21');
  });

  it('Dateien vorab: Endung, leer, zu gross', () => {
    expect(fileFamily('a.VTT')).toBe('transcript');
    expect(fileFamily('b.webm')).toBe('video');
    expect(fileFamily('c.mp3')).toBe('audio');
    expect(fileFamily('d.exe')).toBeNull();
    const files = [new File(['x'], 'a.exe'), new File([], 'b.txt'), new File([new Uint8Array(2 * 1024 * 1024)], 'c.mp4'), new File(['x'], 'd.md')];
    expect(rejected(files, 1).map((r) => [r.file.name, r.reason])).toEqual([
      ['a.exe', 'type'],
      ['b.txt', 'empty'],
      ['c.mp4', 'size']
    ]);
  });
});
