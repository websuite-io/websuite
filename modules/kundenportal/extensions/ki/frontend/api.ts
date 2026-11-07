import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Die KI im Portal im Browser - Gegenstück: `backend/api.py`. */

export interface PortalKiStatus {
  /** „Fragen Sie uns“ ist an (und nicht die Kundenansicht des Teams). */
  enabled: boolean;
  /** Und ein KI-Dienst ist da - erst dann erscheint der Knopf. */
  ready: boolean;
  /** So viele Fragen bleiben heute. */
  remaining: number;
}

export interface PortalKiSettings {
  ask_enabled: boolean;
  /** „Antworten für Kunden“ des Unternehmens `company_id` (Core 1.3.5, Stufe 4). */
  knowledge: string;
  company_id: string;
  daily_limit: number;
  /** Fragen aller Zugänge einer Organisation zusammen am Tag (Kosten). */
  organization_daily_limit: number;
  /** Ob ein KI-Dienst für den Server da ist (Verbindung der Art `ki`) - sonst fehlt der Chat im Portal. */
  ready: boolean;
}

async function call<T>(url: string, method = 'GET', body?: unknown): Promise<T> {
  const init: RequestInit = { method };
  if (method !== 'GET') {
    init.headers = { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() };
    init.body = JSON.stringify(body ?? {});
  }
  const response = await apiFetch(url, init);
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

export const loadPortalKiStatus = () => call<PortalKiStatus>('/api/portal/ki/status');
/** `companyId` leer: das Unternehmen, in dem das Konto gerade arbeitet. */
export const loadPortalKiSettings = (companyId = '') =>
  call<PortalKiSettings>(`/api/kundenportal-ki/settings${companyId ? `?company_id=${encodeURIComponent(companyId)}` : ''}`);
export const savePortalKiSettings = (values: Partial<Omit<PortalKiSettings, 'ready'>>) =>
  call<PortalKiSettings>('/api/kundenportal-ki/settings', 'PUT', values);
