/** Die Endpunkte der Erweiterung - `/api/tickets/helpdesk` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { db } from '#core/api/db.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface CustomerMapping {
  customer: string;
  organization_id: string | null;
  organization_name: string;
  present: boolean;
}

/** Ein Unternehmen, das das Konto sieht, und der Stand seiner Konfiguration - für den Umschalter. */
export interface CompanyState {
  company_id: string;
  company_name: string;
  ready: boolean;
  last_sync_at: string | null;
  last_error: string;
}

export interface HelpdeskSettings {
  /** Wem diese Konfiguration gehört (Core 1.3.5, Stufe 6) - je Unternehmen eine. */
  company_id: string;
  company_name?: string;
  /** Alle sichtbaren Unternehmen mit Stand - ab zweien zeigt die Seite den Umschalter. */
  companies: CompanyState[];
  connection_id: string;
  interval_minutes: number;
  last_sync_at: string | null;
  last_error: string;
  last_report: { tickets?: number; created?: number; updated?: number; comments?: number; sent?: number };
  pending: number;
  customers: CustomerMapping[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/tickets/helpdesk${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const company = (companyId?: string) => (companyId ? `?company_id=${encodeURIComponent(companyId)}` : '');

/** Ohne Unternehmen: das gewählte der Sitzung, unter „Alle“ das erste. */
export const loadHelpdeskSettings = (companyId?: string) => call<HelpdeskSettings>(`/settings${company(companyId)}`);
export const saveHelpdeskSettings = (
  values: Partial<Pick<HelpdeskSettings, 'connection_id' | 'interval_minutes' | 'company_id'>> & {
    customers?: { customer: string; organization_id: string | null }[];
  }
) => call<HelpdeskSettings>('/settings', 'PUT', values);
export const loadCustomers = (connectionId: string) =>
  call<{ customers: { customer: string; suggested: string | null }[] }>(
    `/customers?connection_id=${encodeURIComponent(connectionId)}`
  );
/** Mit Unternehmen nur dessen Helpdesk, sonst alle sichtbaren. */
export const syncNow = (companyId?: string) =>
  call<HelpdeskSettings & { run: { state: string; result?: string; error?: string } }>(`/sync${company(companyId)}`, 'POST');
/** Wo das Ticket im Helpdesk steht - ohne Ticket die Liste. */
export const helpdeskLink = (ticketId = '') =>
  call<{ url: string; linked: boolean }>(`/link${ticketId ? `?ticket_id=${encodeURIComponent(ticketId)}` : ''}`);

/** Die Organisationen des CRM zum Zuordnen - nach Namen. */
export async function loadOrganizations(): Promise<{ id: string; name: string }[]> {
  const result = await db.from('crm_organizations').select('*').order('name').limit(1000);
  if (result.error) throw new Error(result.error.message);
  return (result.data as { id: string; name: string }[]).map((o) => ({ id: o.id, name: o.name }));
}
