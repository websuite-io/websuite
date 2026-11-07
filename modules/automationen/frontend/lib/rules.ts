/** Eigene Regeln - `/api/automationen/rules` (`backend/rules_api.py`), nur für Administratoren. */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export type RuleOp = 'eq' | 'neq' | 'contains' | 'empty' | 'not_empty';
export type RuleAction = 'email' | 'webhook' | 'tool';

export interface RuleCondition {
  field: string;
  op: RuleOp;
  value: string;
}

/** Ein Argument eines Werkzeugs: Text, oder bei Typ `object` Feld → Text (etwa die Felder eines Dokuments). */
export type RuleArgument = string | Record<string, string>;

export interface RuleDraft {
  name: string;
  enabled: boolean;
  trigger: 'event' | 'schedule';
  event: string;
  /** `HH:MM`, Europe/Berlin. */
  time: string;
  /** 0 = Montag. */
  weekdays: number[];
  conditions: RuleCondition[];
  action: RuleAction;
  /** Mail: `to`, `subject`, `text`; Webhook: `url`; Werkzeug: `tool`, `arguments`. */
  config: { to?: string; subject?: string; text?: string; url?: string; tool?: string; arguments?: Record<string, RuleArgument> };
}

export interface Rule extends RuleDraft {
  id: number;
  created_by: string;
  last_run_at: string | null;
  last_ok: boolean | null;
  last_error: string;
  pending: number;
}

export interface RuleTool {
  name: string;
  /** Vom Modul, schon in seiner Sprache. */
  title: string;
  description: string;
  module: string;
  input_schema: {
    properties?: Record<string, ToolProperty>;
    required?: string[];
  };
}

export interface ToolProperty {
  type?: string;
  description?: string;
  enum?: string[];
  /** Woher die Oberfläche Vorschläge holt - eine Adresse unter `/api`, `{argument}` wird ersetzt. */
  'x-options'?: string;
}

export interface ToolOption {
  value: string;
  label: string;
  detail?: string;
}

/**
 * Vorschläge für ein Argument (`x-options`): nur Adressen unter `/api/`, Platzhalter aus den
 * anderen Argumenten. Fehlt ein Platzhalter oder antwortet der Endpunkt nicht: keine Vorschläge.
 */
export async function loadToolOptions(template: string, args: Record<string, RuleArgument>): Promise<ToolOption[]> {
  let missing = false;
  const path = template.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = args[name];
    if (typeof value !== 'string' || !value.trim() || value.includes('{')) missing = true;
    return encodeURIComponent(typeof value === 'string' ? value.trim() : '');
  });
  if (missing || !path.startsWith('/api/') || path.includes('..')) return [];
  const response = await apiFetch(path);
  const parsed = await readJson<{ options: ToolOption[] }>(response);
  return response.ok && parsed ? parsed.options : [];
}

export interface RuleRun {
  id: number;
  state: 'pending' | 'done' | 'failed';
  result: string;
  error: string;
  event: string;
  created_at: string;
  finished_at: string | null;
  payload: Record<string, unknown>;
}

export interface RulesOverview {
  rules: Rule[];
  tools: RuleTool[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/automationen/rules${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' || body === undefined ? undefined : JSON.stringify(body)
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadRules = () => call<RulesOverview>('');
export const createRule = (draft: RuleDraft) => call<RulesOverview & { id: number }>('', 'POST', draft);
export const updateRule = (id: number, draft: RuleDraft) => call<RulesOverview>(`/${id}`, 'PUT', draft);
export const setRuleEnabled = (id: number, enabled: boolean) => call<RulesOverview>(`/${id}`, 'PUT', { enabled });
export const deleteRule = (id: number) => call<RulesOverview>(`/${id}`, 'DELETE');
export const loadRuleRuns = (id: number) => call<{ runs: RuleRun[] }>(`/${id}/runs`);
export const runRuleNow = (id: number) => call<RuleRun>(`/${id}/run`, 'POST', {});

export const emptyRule = (): RuleDraft => ({
  name: '',
  enabled: true,
  trigger: 'event',
  event: '',
  time: '08:00',
  weekdays: [0, 1, 2, 3, 4],
  conditions: [],
  action: 'email',
  config: { to: '', subject: '', text: '' }
});
