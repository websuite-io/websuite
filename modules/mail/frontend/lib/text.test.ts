import { describe, expect, it } from 'vitest';
import { formatSize, pieces, sender, senderName, splitQuote } from './text';

describe('pieces', () => {
  it('macht Webadressen zu Links, Rest bleibt Text', () => {
    expect(pieces('Siehe https://x.example/a. Danke')).toEqual([
      { text: 'Siehe ' },
      { text: 'https://x.example/a', href: 'https://x.example/a' },
      { text: '. Danke' }
    ]);
  });

  it('lässt javascript: als Text', () => {
    const out = pieces('javascript:alert(1) und data:text/html,x');
    expect(out.every((p) => !p.href)).toBe(true);
  });

  it('nimmt mailto', () => {
    expect(pieces('mailto:a@b.example')[0].href).toBe('mailto:a@b.example');
  });
});

describe('splitQuote', () => {
  it('trennt das Zitat am Ende ab', () => {
    const { body, quote } = splitQuote('Danke!\n\nAm Montag schrieb Kim:\n> Frage\n> zwei');
    expect(body).toBe('Danke!');
    expect(quote.startsWith('Am Montag schrieb Kim:')).toBe(true);
  });

  it('ohne Zitat bleibt alles', () => {
    expect(splitQuote('Nur Text')).toEqual({ body: 'Nur Text', quote: '' });
  });
});

it('formatSize', () => {
  expect(formatSize(512)).toBe('512 B');
  expect(formatSize(2048)).toBe('2 KB');
  expect(formatSize(3 * 1024 * 1024)).toBe('3.0 MB');
});

describe('sender', () => {
  it('zeigt die Adresse immer mit', () => {
    expect(sender({ from_name: 'Kim Kunde', from_addr: 'kim@kunde.example' })).toBe('Kim Kunde <kim@kunde.example>');
    expect(sender({ from_name: '', from_addr: 'kim@kunde.example' })).toBe('kim@kunde.example');
  });

  it('verwirft einen Namen, der wie eine Adresse aussieht', () => {
    const message = { from_name: 'chef@firma.example', from_addr: 'boese@fremd.example' };
    expect(senderName(message)).toBe('');
    expect(sender(message)).toBe('boese@fremd.example');
  });
});
