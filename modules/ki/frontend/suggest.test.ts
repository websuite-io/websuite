import { describe, expect, it } from 'vitest';
import { applySuggestion, createStreamReader, sentLength } from './suggest';

const event = (part: unknown) => `data: ${JSON.stringify(part)}\n\n`;

describe('Vorschläge der KI', () => {
  it('liest den Strom, auch wenn ein Stück mitten im Ereignis endet', () => {
    const reader = createStreamReader();
    const raw =
      event({ type: 'start', messageId: 'a' }) +
      event({ type: 'text-start', id: 't' }) +
      event({ type: 'text-delta', id: 't', delta: 'Hallo' }) +
      event({ type: 'text-delta', id: 't', delta: ' Welt' }) +
      event({ type: 'text-end', id: 't' }) +
      event({ type: 'finish' }) +
      'data: [DONE]\n\n';
    const cut = raw.indexOf('Hallo') + 2;
    const events = [...reader.push(raw.slice(0, cut)), ...reader.push(raw.slice(cut)), ...reader.end()];
    expect(events).toEqual([{ type: 'delta', text: 'Hallo' }, { type: 'delta', text: ' Welt' }, { type: 'done' }]);
  });

  it('meldet einen Fehler im Strom und überspringt Unlesbares', () => {
    const reader = createStreamReader();
    const events = reader.push('data: {kaputt\n\n' + event({ type: 'error', errorText: 'Zu lang.' }));
    expect(events).toEqual([{ type: 'error', text: 'Zu lang.' }]);
  });

  it('liest auch Zeilenenden mit \\r\\n und ein letztes Ereignis ohne Leerzeile', () => {
    const reader = createStreamReader();
    expect(reader.push('data: {"type":"text-delta","delta":"A"}\r\n\r\ndata: [DONE]')).toEqual([{ type: 'delta', text: 'A' }]);
    expect(reader.end()).toEqual([{ type: 'done' }]);
  });

  it('ersetzt das Feld oder hängt mit einer Leerzeile an', () => {
    expect(applySuggestion('Alt', '  Neu \n', 'replace')).toBe('Neu');
    expect(applySuggestion('Alt  \n', 'Neu', 'append')).toBe('Alt\n\nNeu');
    expect(applySuggestion('   ', 'Neu', 'append')).toBe('Neu');
  });

  it('zählt, was gesendet wird', () => {
    expect(sentLength({ task: 'abc', text: 'de' }, ' f ', '')).toBe(6);
  });
});
