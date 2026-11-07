/** Die Endpunkte der Erweiterung - `/api/automationen/frappe` (`backend/api.py`), nur für Administratoren. */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface FrappeTrigger {
  doctype: string;
  event: string;
  /** Name des Webhooks in Frappe - leer, solange er nicht angelegt ist. */
  webhook: string;
  /** `ok` oder `error` nach dem letzten Nachziehen. */
  state: string;
  error: string;
  /** `frappe.sales_invoice.on_submit` - so heisst das Ereignis in Regeln und Webhooks. */
  event_name: string;
  fields: string[];
}

export interface FrappeTriggerSettings {
  /** Ist die Verbindung des Moduls Frappe eingerichtet? */
  configured: boolean;
  events: string[];
  triggers: FrappeTrigger[];
  synced_at: string | null;
  last_error: string;
}

export interface FrappeOption {
  value: string;
  label: string;
  detail?: string;
  submittable?: boolean;
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/automationen/frappe${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadTriggerSettings = () => call<FrappeTriggerSettings>('/settings');
export const saveTriggers = (triggers: { doctype: string; event: string }[]) =>
  call<FrappeTriggerSettings>('/settings', 'PUT', { triggers });
export const syncTriggers = () => call<FrappeTriggerSettings>('/sync', 'POST');
/** Neues Token und Geheimnis - die Webhooks in Frappe werden umgeschrieben. */
export const renewSecret = () => call<FrappeTriggerSettings>('/secret', 'POST');
/** Was in Frappe wirklich steht: `"<DocType>|<Ereignis>"` → eingeschaltet. */
export const loadTriggerStatus = () => call<{ ok: boolean; error: string; webhooks: Record<string, boolean> }>('/status');
export const loadDoctypes = () => call<{ options: FrappeOption[] }>('/meta/doctypes').then((r) => r.options);
