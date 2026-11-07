import { describe, expect, it } from 'vitest';
import { askBody, portalLink, requestFromChat } from './assist';

const user = (text: string) => ({ role: 'user' as const, parts: [{ type: 'text' as const, text }] });
const ai = (text: string) => ({ role: 'assistant' as const, parts: [{ type: 'text' as const, text }] });

describe('askBody', () => {
  it('schickt den Verlauf als Rolle und Text, ohne leere und ohne System', () => {
    const body = askBody([user('Hallo'), ai(''), ai('Guten Tag'), { role: 'system', parts: [{ type: 'text', text: 'x' }] }, user('Wann?')]);
    expect(body).toEqual({ messages: [{ role: 'user', content: 'Hallo' }, { role: 'assistant', content: 'Guten Tag' }, { role: 'user', content: 'Wann?' }] });
  });

  it('nimmt nur die letzten zwölf', () => {
    const many = Array.from({ length: 20 }, (_, i) => user(`Frage ${i}`));
    const body = askBody(many);
    expect(body.messages).toHaveLength(12);
    expect(body.messages[0].content).toBe('Frage 8');
  });
});

describe('requestFromChat', () => {
  const labels = { question: 'Meine Frage:', answer: 'Antwort der KI:' };

  it('ist leer ohne Frage', () => {
    expect(requestFromChat([ai('Hallo')], labels)).toBeNull();
  });

  it('nimmt die erste Frage als Betreff, die letzte mit Antwort als Beschreibung', () => {
    const result = requestFromChat([user('Wann habt ihr offen?'), ai('Mo–Fr 8–17 Uhr.'), user('Und samstags?'), ai('Dazu weiß ich nichts.')], labels);
    expect(result).toEqual({
      title: 'Wann habt ihr offen?',
      description: 'Meine Frage:\nUnd samstags?\n\nAntwort der KI:\nDazu weiß ich nichts.'
    });
  });

  it('kürzt einen langen Betreff', () => {
    const result = requestFromChat([user('x'.repeat(200))], labels);
    expect(result?.title.length).toBe(80);
    expect(result?.title.endsWith('…')).toBe(true);
    expect(result?.description).toBe('Meine Frage:\n' + 'x'.repeat(200));
  });
});

describe('portalLink', () => {
  const here = 'https://portal.example';

  it('lässt nur eigene Adressen, Mail und Telefon als Link', () => {
    expect(portalLink('/kundenportal/anliegen', here)).toBe('/kundenportal/anliegen');
    expect(portalLink('https://portal.example/kundenportal', here)).toBe('https://portal.example/kundenportal');
    expect(portalLink('mailto:support@firma.example', here)).toBe('mailto:support@firma.example');
    expect(portalLink('tel:+4930123', here)).toBe('tel:+4930123');
  });

  it('macht fremde Adressen zu Text', () => {
    for (const href of ['https://boese.example/login', 'http://portal.example.boese.example/', '//boese.example/x', 'javascript:alert(1)', 'https://portal.example@boese.example/']) {
      expect(portalLink(href, here)).toBeUndefined();
    }
  });
});
