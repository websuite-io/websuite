import type { UIMessage } from 'ai';

/**
 * Was der Chat rechnet, ohne Svelte - geprüft in `chatText.test.ts`.
 */

/** Was der Server in `start`/`finish` mitschickt (`backend/api.py`, `meta`). */
export interface ChatMeta {
  conversation: string;
  title: string;
  model: string;
}

/** Wie weit ein Werkzeugaufruf ist (KI 0.4, `backend/tools.py`). */
export type ToolStatus = 'running' | 'pending' | 'ok' | 'error' | 'cancelled' | 'expired';

/** Ein Werkzeugaufruf im Chat - Teil `data-tool` im Strom, `tools` an einer gespeicherten Antwort. Nur Text. */
export interface ToolInfo {
  id: string;
  connection: string;
  tool: string;
  title: string;
  /** Ändert Daten und läuft erst nach Bestätigung. */
  writes: boolean;
  /** Die Argumente, lesbar (JSON eingerückt, gekürzt). */
  arguments: string;
  status: ToolStatus;
  /** Die Antwort des Werkzeugs (gekürzt) oder der Fehler. */
  result: string;
  expires_at: string | null;
}

export type KiMessage = UIMessage<ChatMeta, { tool: ToolInfo }>;

/** Eine gespeicherte Nachricht, wie `GET /api/ki/conversations/{id}` sie liefert. */
export interface StoredMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  tools?: ToolInfo[];
}

/**
 * Gespeicherte Nachrichten in die Form des AI SDK. Eine Antwort mit Werkzeugen steht am Server in
 * mehreren Zeilen (je Runde eine) - hier wird sie wieder eine Nachricht: Text und Werkzeuge in der
 * Reihenfolge der Runden.
 */
export function toUiMessages(stored: StoredMessage[]): KiMessage[] {
  const out: KiMessage[] = [];
  for (const m of stored) {
    const parts: KiMessage['parts'] = [];
    if (m.content) parts.push({ type: 'text', text: m.content });
    for (const tool of m.tools ?? []) parts.push({ type: 'data-tool', id: tool.id, data: tool });
    const previous = out.at(-1);
    if (m.role === 'assistant' && previous?.role === 'assistant') {
      previous.parts.push(...parts);
    } else {
      out.push({ id: m.id, role: m.role, parts: parts.length ? parts : [{ type: 'text', text: '' }] });
    }
  }
  return out;
}

/** Was eine Antwort zeigt: Textblöcke und Werkzeugaufrufe in ihrer Reihenfolge. */
export type Segment = { kind: 'text'; text: string } | { kind: 'tool'; tool: ToolInfo };

export function segments(message: Pick<KiMessage, 'parts'>): Segment[] {
  const out: Segment[] = [];
  for (const part of message.parts) {
    if (part.type === 'text') {
      const last = out.at(-1);
      if (last?.kind === 'text') last.text += part.text;
      else if (part.text) out.push({ kind: 'text', text: part.text });
    } else if (part.type === 'data-tool') {
      out.push({ kind: 'tool', tool: part.data });
    }
  }
  return out;
}

/** Der Stand, den der Chat zeigt - eine wartende Bestätigung verfällt auch ohne Nachricht vom Server. */
export function toolState(tool: Pick<ToolInfo, 'status' | 'expires_at'>, now: number = Date.now()): ToolStatus {
  if (tool.status === 'pending' && tool.expires_at && Date.parse(tool.expires_at) <= now) return 'expired';
  return tool.status;
}

/** Der ganze Text einer Nachricht (alle Textteile hintereinander). */
export function messageText(message: Pick<UIMessage, 'parts'>): string {
  return message.parts.map((part) => (part.type === 'text' ? part.text : '')).join('');
}

/** Der Text der letzten Nachricht des Benutzers - nur der geht an den Server, der Verlauf liegt dort. */
export function lastUserText(messages: Pick<UIMessage, 'role' | 'parts'>[]): string {
  for (let i = messages.length - 1; i >= 0; i--) {
    if (messages[i].role === 'user') return messageText(messages[i]);
  }
  return '';
}

/** Die Kennung der Unterhaltung aus der jüngsten Antwort, die sie nennt - oder `null`. */
export function conversationOf(messages: { metadata?: unknown }[]): ChatMeta | null {
  for (let i = messages.length - 1; i >= 0; i--) {
    const meta = messages[i].metadata as Partial<ChatMeta> | undefined;
    if (meta && typeof meta.conversation === 'string' && meta.conversation) {
      return { conversation: meta.conversation, title: String(meta.title ?? ''), model: String(meta.model ?? '') };
    }
  }
  return null;
}

/**
 * Ein Fehler als Satz. Lehnt der Server ab, steckt im Fehler des AI SDK der rohe Inhalt der
 * Antwort - bei django-ninja `{"detail": "…"}`; ein Fehler im Strom bringt nur den Satz.
 */
export function errorText(error: unknown, fallback: string): string {
  const raw = error instanceof Error ? error.message : typeof error === 'string' ? error : '';
  const text = raw.trim();
  if (!text) return fallback;
  if (text.startsWith('{')) {
    try {
      const parsed = JSON.parse(text) as { detail?: unknown };
      return typeof parsed.detail === 'string' && parsed.detail ? parsed.detail : fallback;
    } catch {
      return fallback;
    }
  }
  // Eine Seite des Proxys (502 …) oder ein Stacktrace gehört nicht in den Chat.
  return text.startsWith('<') || text.length > 300 ? fallback : text;
}

/** Was die Eingabe mit einer Taste tut: Enter sendet, Shift+Enter macht eine neue Zeile. */
export function keyAction(event: Pick<KeyboardEvent, 'key' | 'shiftKey' | 'isComposing'>): 'send' | 'none' {
  return event.key === 'Enter' && !event.shiftKey && !event.isComposing ? 'send' : 'none';
}
