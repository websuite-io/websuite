import { Chat } from '@ai-sdk/svelte';
import { DefaultChatTransport } from 'ai';
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch } from '#core/api/http.ts';
import {
  changeConversation,
  loadConversation,
  loadConversations,
  loadStatus,
  loadToolConnections,
  type Conversation,
  type KiStatus,
  type ToolConnection
} from './api';
import { conversationOf, lastUserText, toUiMessages, type KiMessage } from './chatText';

/**
 * Eine Unterhaltung im Browser: der `Chat` des AI SDK (Verlauf, Status, Senden, Stopp) über
 * `DefaultChatTransport` an `/api/ki/chat`, dazu Kennung, Titel und Modell.
 *
 * An den Server geht nur die neue Frage samt Kennung und Modell - den Verlauf kennt er selbst.
 * Die Kennung einer neuen Unterhaltung kommt mit der Antwort (`messageMetadata`).
 *
 * Mini-Chat und grosse Ansicht halten ihre Sitzung hier (`mini`, `large`), nicht in der Komponente:
 * schliesst man das Popover oder wechselt die Seite, läuft eine Antwort weiter.
 *
 * Andere Endpunkte (KI 0.3, über `modules/ki/public`): `transport.api` ist die Adresse, `transport.body`
 * baut den Rumpf aus dem Verlauf - etwa das Kunden-Portal, das keine Unterhaltung am Server hat und
 * darum den Verlauf mitschickt.
 */
export interface ChatTransport {
  /** Wohin die Frage geht - Vorgabe `/api/ki/chat`. */
  api?: string;
  /** Der Rumpf der Anfrage - Vorgabe: die neue Frage, Kennung und Modell (den Verlauf kennt der Server). */
  body?: (messages: KiMessage[], session: ChatSession) => Record<string, unknown>;
}

export class ChatSession {
  conversationId = $state<string | null>(null);
  title = $state('');
  /** Gewählt - leer: die Vorgabe der Unterhaltung oder der Verbindung. */
  model = $state('');
  /** Die MCP-Verbindungen, deren Werkzeuge mitlaufen (KI 0.4) - neu: keine, das spart Tokens. */
  connections = $state<string[]>([]);
  loading = $state(false);
  loadError = $state('');
  chat = $state.raw<Chat<KiMessage>>(undefined as unknown as Chat<KiMessage>);
  /** Gerufen, sobald eine Antwort fertig ist (auch abgebrochen) - etwa um die Liste neu zu holen. */
  onSaved: ((session: ChatSession) => void) | null = null;

  #transport: ChatTransport;

  constructor(conversationId: string | null = null, transport: ChatTransport = {}) {
    this.#transport = transport;
    this.chat = this.#make([]);
    if (conversationId) void this.open(conversationId);
  }

  #make(messages: KiMessage[]): Chat<KiMessage> {
    const transport = this.#transport ?? {};
    return new Chat<KiMessage>({
      messages,
      transport: new DefaultChatTransport<KiMessage>({
        api: transport.api ?? '/api/ki/chat',
        fetch: ((input: RequestInfo | URL, init?: RequestInit) =>
          apiFetch(input instanceof Request ? input.url : String(input), init)) as typeof fetch,
        prepareSendMessagesRequest: ({ messages: all, body }) => {
          const headers = { 'X-CSRFToken': csrfToken() };
          // Eine Bestätigung (KI 0.4): nur Kennung und Wahl - was läuft, weiß allein der Server.
          const confirm = (body as { confirm?: { call: string; action: 'run' | 'cancel' } } | undefined)?.confirm;
          if (confirm && !transport.body) {
            return {
              api: '/api/ki/chat/confirm',
              body: { conversation_id: this.conversationId, call: confirm.call, action: confirm.action },
              headers
            };
          }
          return {
            body: transport.body
              ? transport.body(all, this)
              : {
                  text: lastUserText(all),
                  conversation_id: this.conversationId,
                  model: this.model || undefined,
                  connections: this.connections
                },
            headers
          };
        }
      }),
      onFinish: ({ messages: all }) => {
        const meta = conversationOf(all);
        if (meta) {
          this.conversationId = meta.conversation;
          this.title = meta.title;
          if (!this.model) this.model = meta.model;
        }
        this.onSaved?.(this);
        void kiState.refresh();
      }
    });
  }

  get busy(): boolean {
    return this.chat.status === 'submitted' || this.chat.status === 'streaming';
  }

  /** Eine gespeicherte Unterhaltung laden - ersetzt, was gerade offen ist. */
  async open(id: string): Promise<void> {
    if (id === this.conversationId && !this.loadError) return;
    this.chat.stop();
    this.loading = true;
    this.loadError = '';
    this.conversationId = id;
    try {
      const found = await loadConversation(id);
      this.title = found.title;
      this.model = found.model;
      this.connections = found.tool_connections ?? [];
      this.chat = this.#make(toUiMessages(found.messages));
    } catch (error) {
      this.loadError = (error as Error).message;
      this.chat = this.#make([]);
    } finally {
      this.loading = false;
    }
  }

  /** Eine neue, leere Unterhaltung - die Wahl des Modells bleibt, Werkzeuge sind wieder aus. */
  reset(): void {
    this.chat.stop();
    this.conversationId = null;
    this.connections = [];
    this.title = '';
    this.loadError = '';
    this.chat = this.#make([]);
  }

  send(text: string): void {
    const clean = text.trim();
    if (!clean || this.busy) return;
    void this.chat.sendMessage({ text: clean });
  }

  stop(): void {
    void this.chat.stop();
  }

  /** Ein änderndes Werkzeug ausführen oder abbrechen - die Antwort geht in derselben Nachricht weiter. */
  confirm(call: string, action: 'run' | 'cancel'): void {
    if (this.busy || !this.conversationId) return;
    void this.chat.sendMessage(undefined, { body: { confirm: { call, action } } });
  }

  /** Die Werkzeuge einer Verbindung mitlaufen lassen oder nicht. */
  toggleConnection(id: string): void {
    this.connections = this.connections.includes(id) ? this.connections.filter((c) => c !== id) : [...this.connections, id];
  }

  /** Ein anderes Modell - an einer gespeicherten Unterhaltung gleich am Server. */
  async chooseModel(model: string): Promise<void> {
    this.model = model;
    if (this.conversationId) await changeConversation(this.conversationId, { model });
  }
}

/** Was alle Ansichten teilen: ob der Chat geht, die Liste der Unterhaltungen, der Mini-Chat. */
function createState() {
  let status = $state<KiStatus | null>(null);
  let conversations = $state<Conversation[]>([]);
  let mini: ChatSession | null = null;
  /** Die Sitzung der grossen Ansicht `/ki` - bleibt beim Wechsel von `/ki` auf `/ki/<id>`. */
  let large: ChatSession | null = null;
  let asking: Promise<void> | null = null;
  let toolConnections = $state<ToolConnection[] | null>(null);
  let toolsAsking: Promise<void> | null = null;

  return {
    get status() {
      return status;
    },
    get conversations() {
      return conversations;
    },
    /** Die MCP-Verbindungen mit Werkzeugen für dieses Konto - `null`, solange nicht gefragt. */
    get toolConnections() {
      return toolConnections;
    },
    /** Einmal fragen; scheitert es, gibt es eben keine Auswahl. */
    ensureTools(): Promise<void> {
      if (toolConnections) return Promise.resolve();
      toolsAsking ??= loadToolConnections()
        .then((found) => {
          toolConnections = found;
        })
        .catch(() => {
          toolConnections = [];
        })
        .finally(() => (toolsAsking = null));
      return toolsAsking;
    },
    get mini(): ChatSession {
      mini ??= new ChatSession();
      return mini;
    },
    get large(): ChatSession {
      large ??= new ChatSession();
      return large;
    },
    async refreshStatus(): Promise<void> {
      try {
        status = await loadStatus();
      } catch {
        status = null;
      }
    },
    /** Einmal fragen, auch wenn viele Knöpfe zugleich danach fragen (die Vorschläge an Textfeldern). */
    ensureStatus(): Promise<void> {
      if (status) return Promise.resolve();
      asking ??= this.refreshStatus().finally(() => (asking = null));
      return asking;
    },
    async refresh(): Promise<void> {
      if (!status?.allowed) return;
      try {
        conversations = await loadConversations();
      } catch {
        /* Bisheriger Stand bleibt. */
      }
    },
    forget(id: string): void {
      conversations = conversations.filter((c) => c.id !== id);
      for (const session of [mini, large]) if (session?.conversationId === id) session.reset();
    },
    renamed(changed: Conversation): void {
      conversations = conversations.map((c) => (c.id === changed.id ? changed : c));
      for (const session of [mini, large]) if (session?.conversationId === changed.id) session.title = changed.title;
    }
  };
}

export const kiState = createState();
