import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { StoredMessage } from './chatText';

/** Die KI im Browser - Gegenstück: `modules/ki/backend/api.py`. Der Schlüssel des Dienstes kommt nie hierher. */

export interface KiStatus {
  /** Recht `ki.chat` (Administratoren haben es). */
  allowed: boolean;
  /** Und eine Verbindung ist da. */
  ready: boolean;
  admin: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  model: string;
  created_at: string;
  updated_at: string;
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const send = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

const one = (id: string) => `/api/ki/conversations/${encodeURIComponent(id)}`;

export const loadStatus = async () => json<KiStatus>(await apiFetch('/api/ki/status'));
export const loadConversations = async () =>
  (await json<{ conversations: Conversation[] }>(await apiFetch('/api/ki/conversations'))).conversations;
export const loadConversation = async (id: string) =>
  json<Conversation & { messages: StoredMessage[]; tool_connections?: string[] }>(await apiFetch(one(id)));
export const changeConversation = async (id: string, change: { title?: string; model?: string }) =>
  json<Conversation>(await apiFetch(one(id), send('PATCH', change)));
export const deleteConversation = async (id: string) => json<{ ok: boolean }>(await apiFetch(one(id), send('DELETE')));
/** Ein Agent neben den Modellen (KI 1.1, etwa ein Workflow in n8n) - nie mit Adresse oder Schlüssel. */
export interface Agent {
  id: string;
  label: string;
  description: string;
}
export const loadModels = async () =>
  json<{ models: string[]; default: string; agents?: Agent[] }>(await apiFetch('/api/ki/models'));
/** Welcher Anbieter für das eigene Konto gilt - Name und Angabe dazu (Verbindung, Stufe), nie der Schlüssel. */
export interface ActiveProvider {
  provider: string;
  label: string;
  detail: string;
}

/** Grenzen der KI (KI 1.0, `backend/limits.py`) - 0 bei Anfragen und Token heißt keine Grenze. */
export interface KiLimits {
  history_chars: number;
  answer_seconds: number;
  daily_requests: number;
  daily_tokens: number;
}

export interface KiSettings {
  connection_id: string;
  active: ActiveProvider | null;
  limits: KiLimits;
}

export const loadSettings = async () => json<KiSettings>(await apiFetch('/api/ki/settings'));
export const saveSettings = async (settings: { connection_id: string; limits?: Partial<KiLimits> }) =>
  json<KiSettings>(await apiFetch('/api/ki/settings', send('PUT', settings)));

/** Verbrauch eines Kontos heute und in sieben Tagen; eigene Grenze oder `null` (die Vorgabe). */
export interface UsageRow {
  id: number;
  username: string;
  name: string;
  requests: number;
  tokens: number;
  requests_week: number;
  tokens_week: number;
  daily_requests: number | null;
  daily_tokens: number | null;
}

export interface UsageOverview {
  day: string;
  accounts: UsageRow[];
  server: { requests: number; tokens: number; requests_week: number; tokens_week: number };
  limits: KiLimits;
}

export const loadUsage = async () => json<UsageOverview>(await apiFetch('/api/ki/usage'));
export const saveAccountLimit = async (id: number, limit: { daily_requests: number | null; daily_tokens: number | null }) =>
  json<{ ok: boolean }>(await apiFetch(`/api/ki/usage/${encodeURIComponent(String(id))}`, send('PUT', limit)));

/** Wofür ein Vorschlag gilt - Art und Kennung des Objekts (vom Platz), das Feld (vom Beitrag). */
export interface SuggestTarget {
  kind: string;
  id: string;
  field: string;
  /** Schalter des Kontexts, etwa `internal` (interne Notizen mitsenden). */
  options?: Record<string, boolean>;
}

export interface SuggestOption {
  name: string;
  label: string;
  hint: string;
  value: boolean;
}

/** Was gesendet würde - so, wie der Server es baut. */
export interface SuggestContext {
  title: string;
  task: string;
  text: string;
  options: SuggestOption[];
}

export const loadSuggestContext = async (target: SuggestTarget) =>
  json<SuggestContext>(await apiFetch('/api/ki/suggest/context', send('POST', target)));

/**
 * Den Vorschlag holen; die Antwort ist der Strom (`suggest.ts` liest ihn). Wirft mit dem Satz des
 * Servers, wenn er gar nicht erst beginnt (Recht, Bremse, Dienst nicht erreichbar).
 */
export async function requestSuggestion(
  target: SuggestTarget & { instruction: string; draft: string },
  signal: AbortSignal
): Promise<Response> {
  const response = await apiFetch('/api/ki/suggest', { ...send('POST', target), signal });
  if (!response.ok || !response.body) throw new Error(failureMessage(response, await readJson(response)));
  return response;
}

/** Eine MCP-Verbindung mit Werkzeugen, die das eigene Konto nutzen darf (KI 0.4). */
export interface ToolConnection {
  id: string;
  label: string;
  prefix: string;
  tools: { name: string; title: string; writes: boolean; direct: boolean }[];
}

export const loadToolConnections = async () =>
  (await json<{ connections: ToolConnection[] }>(await apiFetch('/api/ki/tools'))).connections;
