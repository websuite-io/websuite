import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { ModuleEvent } from '#core/api/events.ts';

export type { ModuleEvent };

/**
 * Webhooks - Einstellungen → Verbindungen → Webhooks. Gegenstück:
 * `core/extensions/webhooks/backend/webhooks_api.py` (Erweiterung `core.webhooks`). Nur für
 * Administratoren. Das Geheimnis kommt nur beim Anlegen und Erneuern zurück.
 */

export interface Webhook {
  id: string;
  label: string;
  url: string;
  events: string[];
  enabled: boolean;
  /** Leer: von Hand angelegt. Sonst das Modul, das es verwaltet. */
  module: string;
  failures: number;
  disabled_reason: string;
  last_delivery_at: string | null;
  last_delivery_ok: boolean | null;
  pending: number;
  created_at: string;
  secret?: string;
}

export interface WebhookDelivery {
  id: string;
  event_id: string;
  event: string;
  state: 'pending' | 'done' | 'failed';
  attempts: number;
  last_status: number | null;
  last_error: string;
  created_at: string;
  next_attempt_at: string;
  finished_at: string | null;
  payload: Record<string, unknown>;
}

export interface WebhooksOverview {
  webhooks: Webhook[];
  events: ModuleEvent[];
  created?: Webhook;
}

export interface WebhookDraft {
  label: string;
  url: string;
  events: string[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' || body === undefined ? undefined : JSON.stringify(body)
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadWebhooks = () => call<WebhooksOverview>('/webhooks');
export const createWebhook = (draft: WebhookDraft) => call<WebhooksOverview>('/webhooks', 'POST', draft);
export const updateWebhook = (id: string, values: Partial<WebhookDraft> & { enabled?: boolean }) =>
  call<WebhooksOverview>(`/webhooks/${id}`, 'PUT', values);
export const deleteWebhook = (id: string) => call<WebhooksOverview>(`/webhooks/${id}`, 'DELETE');
export const renewSecret = (id: string) => call<Webhook>(`/webhooks/${id}/secret`, 'POST', {});
export const loadDeliveries = (id: string) => call<{ deliveries: WebhookDelivery[] }>(`/webhooks/${id}/deliveries`);
export const sendTest = (id: string) => call<WebhookDelivery>(`/webhooks/${id}/test`, 'POST', {});
export const resendDelivery = (id: string) => call<WebhookDelivery>(`/webhooks/deliveries/${id}/resend`, 'POST', {});
