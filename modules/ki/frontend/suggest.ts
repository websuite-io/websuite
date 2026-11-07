/**
 * Vorschläge an Textfeldern (KI 0.2) - das Rechenbare: den Strom lesen und den Vorschlag ins Feld
 * bringen. Gegenstück: `POST /api/ki/suggest` in `modules/ki/backend/api.py`.
 *
 * Der Strom ist derselbe wie im Chat („UI Message Stream“ des AI SDK: Zeilen `data: {json}`, durch
 * eine Leerzeile getrennt, am Ende `data: [DONE]`). Ein Vorschlag ist keine Unterhaltung, also kein
 * `Chat` des AI SDK - nur dieser kleine Leser.
 */

/** Was aus dem Strom kommt: ein Stück Text, ein Fehler mit Satz für Menschen, das Ende. */
export type StreamEvent = { type: 'delta'; text: string } | { type: 'error'; text: string } | { type: 'done' };

/** Liest den Strom Stück für Stück - ein Stück endet nicht an einem Ereignis. */
export function createStreamReader(): { push(chunk: string): StreamEvent[]; end(): StreamEvent[] } {
  let buffer = '';

  function parse(block: string): StreamEvent | null {
    const data = block
      .split('\n')
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice(5).trimStart())
      .join('\n');
    if (!data) return null;
    if (data === '[DONE]') return { type: 'done' };
    try {
      const part = JSON.parse(data) as { type?: string; delta?: unknown; errorText?: unknown };
      if (part.type === 'text-delta' && typeof part.delta === 'string') return { type: 'delta', text: part.delta };
      if (part.type === 'error') return { type: 'error', text: String(part.errorText ?? '') };
    } catch {
      /* Unlesbares Ereignis - überspringen wie der Server ein unlesbares Stück. */
    }
    return null;
  }

  function drain(final: boolean): StreamEvent[] {
    const blocks = buffer.replace(/\r\n/g, '\n').split('\n\n');
    buffer = final ? '' : (blocks.pop() ?? '');
    return blocks.map(parse).filter((e): e is StreamEvent => e !== null);
  }

  return {
    push(chunk: string) {
      buffer += chunk;
      return drain(false);
    },
    end() {
      return drain(true);
    }
  };
}

export type ApplyMode = 'replace' | 'append';

/** Den Vorschlag übernehmen: das Feld ersetzen oder ihn mit einer Leerzeile anhängen. */
export function applySuggestion(current: string, suggestion: string, mode: ApplyMode): string {
  const text = suggestion.trim();
  if (mode === 'replace' || !current.trim()) return text;
  return `${current.replace(/\s+$/, '')}\n\n${text}`;
}

/** Was die Vorschau „Was gesendet wird“ zählt - Zeichen, wie der Server kürzt. */
export function sentLength(context: { task: string; text: string }, draft: string, instruction: string): number {
  return context.task.length + context.text.length + draft.trim().length + instruction.trim().length;
}
