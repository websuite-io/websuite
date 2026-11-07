/** Die Endpunkte des Moduls - `/api/automationen` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface AutomationProvider {
  name: string;
  /** Schlüssel für `t()`. */
  label: string;
  /** Verbunden? */
  ready: boolean;
}

export interface AutomationTemplate {
  /** `crm.neuer_lead_begruessen` */
  id: string;
  provider: string;
  version: string;
  module: string;
  needs: string[];
  events: string[];
  /** Was im Programm noch einzutragen ist - Schlüssel `automationen.<programm>.setup.<…>`. */
  setup: string[];
  installed: boolean;
}

export interface Automation {
  id: number;
  template: string;
  provider: string;
  version: string;
  remote_id: string;
  active: boolean;
  /** Warum das Programm sie nicht einschaltet (etwa ein fehlender Mail-Zugang) - leer, wenn sie läuft. */
  problem: string;
  /** Ist die Erweiterung des Programms eingeschaltet? */
  available: boolean;
  /** Version der Vorlage im Katalog - neuer als `version` heisst: Update da. */
  latest_version: string;
  update_available: boolean;
  /** Zeigt das Programm Läufe? */
  has_runs: boolean;
  /** Läuft als eigene Regel der WebSuite (Frappe) statt als Workflow im Programm. */
  local: boolean;
  edit_url: string;
  webhook: {
    id: string;
    enabled: boolean;
    last_delivery_at: string | null;
    last_delivery_ok: boolean | null;
    failures: number;
    disabled_reason: string;
  } | null;
  created_at: string;
}

export interface AutomationsOverview {
  providers: AutomationProvider[];
  catalog: AutomationTemplate[];
  automations: Automation[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/automationen${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' || body === undefined ? undefined : JSON.stringify(body)
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadAutomations = () => call<AutomationsOverview>('');
export const installTemplate = (provider: string, template: string) =>
  call<AutomationsOverview>('/installed', 'POST', { provider, template });
export const setAutomationActive = (id: number, active: boolean) =>
  call<AutomationsOverview>(`/installed/${id}`, 'PUT', { active });
export const removeAutomation = (id: number) => call<AutomationsOverview>(`/installed/${id}`, 'DELETE');

export interface AutomationRun {
  id: string;
  status: 'success' | 'error' | 'running' | 'waiting';
  started_at: string | null;
  stopped_at: string | null;
  /** Der Lauf im Programm. */
  url: string;
}

/** `replaced`: an Ort und Stelle; `copied`: in n8n geändert - die alte Fassung blieb ausgeschaltet stehen. */
export const updateAutomation = (id: number) =>
  call<AutomationsOverview & { mode: 'replaced' | 'copied' }>(`/installed/${id}/update`, 'POST', {});
export const loadRuns = (id: number) => call<{ runs: AutomationRun[]; error: string }>(`/installed/${id}/runs`);
export const loadLastRuns = () => call<Record<string, { run: AutomationRun | null; error: string }>>('/runs');

/** Titel einer Vorlage aus den Texten ihrer Erweiterung. */
export const templateKey = (provider: string, template: string, part: 'title' | 'description') =>
  `automationen.${provider}.template.${template}.${part}`;

/** Eine Automation, die im Programm selbst angelegt ist (etwa eine Benachrichtigung in Frappe). */
export interface ExternalAutomation {
  id: string;
  provider: string;
  name: string;
  /** Schlüssel für `t()`, etwa `automationen.frappe.kind.notification`. */
  kind: string;
  enabled: boolean;
  /** Lässt sie sich von hier schalten? Sonst nur ansehen und im Programm öffnen. */
  switchable: boolean;
  subject: string;
  app: string;
  url: string;
  detail: string;
  last_run_at: string;
  last_error: string;
}

export interface ExternalGroup {
  provider: string;
  label: string;
  items: ExternalAutomation[];
  error: string;
}

export const loadExternal = () => call<{ providers: ExternalGroup[] }>('/external');
export const setExternalEnabled = (provider: string, id: string, enabled: boolean) =>
  call<{ providers: ExternalGroup[] }>(`/external/${encodeURIComponent(provider)}/${encodeURIComponent(id)}`, 'PUT', { enabled });
