import { describe, expect, it } from 'vitest';
import { conversationOf, errorText, keyAction, lastUserText, messageText, segments, toolState, toUiMessages, type ToolInfo } from './chatText';

describe('Chat der KI', () => {
  it('macht aus gespeicherten Nachrichten die des AI SDK', () => {
    const ui = toUiMessages([
      { id: 'a', role: 'user', content: 'Hallo' },
      { id: 'b', role: 'assistant', content: '**Hi**' }
    ]);
    expect(ui).toEqual([
      { id: 'a', role: 'user', parts: [{ type: 'text', text: 'Hallo' }] },
      { id: 'b', role: 'assistant', parts: [{ type: 'text', text: '**Hi**' }] }
    ]);
    expect(messageText(ui[1])).toBe('**Hi**');
  });

  it('schickt nur die letzte Frage', () => {
    const ui = toUiMessages([
      { id: 'a', role: 'user', content: 'Eins' },
      { id: 'b', role: 'assistant', content: 'Antwort' },
      { id: 'c', role: 'user', content: 'Zwei' }
    ]);
    expect(lastUserText(ui)).toBe('Zwei');
    expect(lastUserText([])).toBe('');
  });

  it('findet die Unterhaltung in der jüngsten Antwort', () => {
    expect(conversationOf([{ metadata: { conversation: 'c1', title: 'T', model: 'm' } }, { metadata: undefined }])).toEqual({
      conversation: 'c1',
      title: 'T',
      model: 'm'
    });
    expect(conversationOf([{}])).toBeNull();
  });

  it('zeigt vom Fehler nur den Satz', () => {
    const fallback = 'Ging nicht';
    expect(errorText(new Error('{"detail": "Zu viele Fragen"}'), fallback)).toBe('Zu viele Fragen');
    expect(errorText(new Error('Der KI-Dienst ist nicht erreichbar.'), fallback)).toBe('Der KI-Dienst ist nicht erreichbar.');
    expect(errorText(new Error('<html>502</html>'), fallback)).toBe(fallback);
    expect(errorText(new Error('{kaputt'), fallback)).toBe(fallback);
    expect(errorText(undefined, fallback)).toBe(fallback);
  });

  it('sendet mit Enter, nicht mit Shift+Enter oder beim Schreiben mit IME', () => {
    expect(keyAction({ key: 'Enter', shiftKey: false, isComposing: false })).toBe('send');
    expect(keyAction({ key: 'Enter', shiftKey: true, isComposing: false })).toBe('none');
    expect(keyAction({ key: 'Enter', shiftKey: false, isComposing: true })).toBe('none');
    expect(keyAction({ key: 'a', shiftKey: false, isComposing: false })).toBe('none');
  });
});

const tool = (extra: Partial<ToolInfo> = {}): ToolInfo => ({
  id: 't1',
  connection: 'Affine Wiki',
  tool: 'suchen',
  title: 'Suchen',
  writes: false,
  arguments: '{}',
  status: 'ok',
  result: 'Ergebnis',
  expires_at: null,
  ...extra
});

describe('Werkzeuge im Chat (KI 0.4)', () => {
  it('fügt die Runden einer Antwort wieder zu einer Nachricht zusammen', () => {
    const ui = toUiMessages([
      { id: 'a', role: 'user', content: 'Such' },
      { id: 'b', role: 'assistant', content: 'Ich suche.', tools: [tool()] },
      { id: 'c', role: 'assistant', content: 'Gefunden.' },
      { id: 'd', role: 'user', content: 'Danke' }
    ]);
    expect(ui.map((m) => m.id)).toEqual(['a', 'b', 'd']);
    expect(ui[1].parts.map((p) => p.type)).toEqual(['text', 'data-tool', 'text']);
    expect(messageText(ui[1])).toBe('Ich suche.Gefunden.');
  });

  it('zeigt Text und Werkzeuge in ihrer Reihenfolge', () => {
    const found = segments({
      parts: [
        { type: 'text', text: 'Eins ' },
        { type: 'text', text: 'zwei' },
        { type: 'data-tool', id: 't1', data: tool() },
        { type: 'text', text: '' },
        { type: 'text', text: 'Drei' }
      ]
    });
    expect(found).toEqual([
      { kind: 'text', text: 'Eins zwei' },
      { kind: 'tool', tool: tool() },
      { kind: 'text', text: 'Drei' }
    ]);
  });

  it('eine Antwort nur mit Werkzeug hat keinen leeren Text', () => {
    const [message] = toUiMessages([{ id: 'b', role: 'assistant', content: '', tools: [tool()] }]);
    expect(segments(message)).toEqual([{ kind: 'tool', tool: tool() }]);
  });

  it('eine wartende Bestätigung verfällt mit der Zeit', () => {
    const now = Date.parse('2026-10-27T12:00:00Z');
    expect(toolState(tool({ status: 'pending', expires_at: '2026-10-27T12:10:00Z' }), now)).toBe('pending');
    expect(toolState(tool({ status: 'pending', expires_at: '2026-10-27T11:59:59Z' }), now)).toBe('expired');
    expect(toolState(tool({ status: 'ok' }), now)).toBe('ok');
  });
});
