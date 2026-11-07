import type { Connection } from './connections';
import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * MCP-Verbindungen (Core 1.3.6) - Einstellungen → Verbindungen → MCP-Server
 * (`platform/mcp_connections_api.py`). Anlegen, Prüfen und Löschen laufen über
 * `connections.ts` (Art `mcp`); hier die Werkzeuge, ihre Freigaben, das Protokoll und die
 * Vorschläge der Module. Nur für Administratoren.
 */

export interface McpTool {
  name: string;
  title: string;
  /** Text des fremden Servers - nur als Text zeigen. */
  description: string;
  read_only_hint: boolean | null;
  destructive_hint: boolean | null;
  enabled: boolean;
  writes: boolean;
  /** Ein änderndes Werkzeug darf ohne Rückfrage laufen (etwa über `/mcp`). */
  direct: boolean;
  /** Leer: nur Administratoren; `*`: alle; sonst Namen von Gruppen. */
  groups: string[];
  fetched_at: string | null;
}

export interface McpConnection extends Connection {
  prefix: string;
  tools: McpTool[];
}

export interface McpSuggestion {
  source: string;
  id: string;
  module: string;
  label: string;
  url: string;
  auth: string;
  has_secret: boolean;
}

export interface McpOverview {
  connections: McpConnection[];
  groups: string[];
  suggestions: McpSuggestion[];
  id?: string;
}

export interface McpCallEntry {
  id: number;
  at: string;
  user: string;
  connection: string;
  connection_id: string | null;
  tool: string;
  via: string;
  ok: boolean;
  duration_ms: number;
  error: string;
}

export type McpToolChange = Partial<Pick<McpTool, 'enabled' | 'writes' | 'direct' | 'groups'>> & { name: string };

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export const loadMcp = async () => parsed<McpOverview>(await apiFetch('/api/mcp-connections'));
export const updateMcpTool = async (id: string, change: McpToolChange) =>
  parsed<McpOverview>(await apiFetch(`/api/mcp-connections/${encodeURIComponent(id)}/tools`, json('PUT', change)));
export const loadMcpCalls = async (connection = '') =>
  parsed<{ calls: McpCallEntry[] }>(
    await apiFetch(`/api/mcp-connections/calls${connection ? `?connection=${encodeURIComponent(connection)}` : ''}`)
  );
export const adoptMcpSuggestion = async (source: string, id: string) =>
  parsed<McpOverview>(await apiFetch('/api/mcp-connections/suggestions', json('POST', { source, id })));

/** Wer ein Werkzeug nutzen darf, in Worten: Gruppen, „alle“ oder nur Administratoren. */
export const ADMINS_ONLY: string[] = [];
export const EVERYONE = '*';
