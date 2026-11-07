import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Mehrere Unternehmen im CRM (CRM 0.8) - `/api/crm/settings` und `/api/crm/organizations/{id}/states`
 * (`modules/crm/backend/api.py`, Regeln in `states.py`).
 *
 * Die Kundenkartei ist **gemeinsam** (eine Organisation für alle Unternehmen, ihr Status je
 * Unternehmen) oder **getrennt** (jedes Unternehmen sieht nur seine). Rein, ohne Runes.
 */

export type CustomerFile = 'shared' | 'separate';

export interface CompanyState {
  company_id: string;
  company_name: string;
  company_short: string;
  company_color: string;
  /** In diesem Unternehmen angelegt - sein Stand steht an der Organisation selbst. */
  owner: boolean;
  /** Leer: in diesem Unternehmen ohne Status. */
  status: string;
  source: string;
  assigned_to_id: number | null;
  assigned_to_username: string;
  contact_id: string | null;
  last_contacted_at: string | null;
}

export interface OrganizationStates {
  customer_file: CustomerFile;
  /** Das Unternehmen, dessen Stand die Liste zeigt - `null` bei getrennter Kartei. */
  viewing: string | null;
  states: CompanyState[];
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || body === null) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: JSON.stringify(body)
});

let cached: Promise<CustomerFile> | null = null;

/** Gemeinsam oder getrennt - einmal je Seite gelesen; bei einem Fehler gemeinsam (die Vorgabe). */
export function loadCustomerFile(): Promise<CustomerFile> {
  cached ??= apiFetch('/api/crm/settings')
    .then((response) => parsed<{ customer_file: CustomerFile }>(response))
    .then((body) => (body.customer_file === 'separate' ? 'separate' : 'shared'))
    .catch(() => {
      cached = null;
      return 'shared' as CustomerFile;
    });
  return cached;
}

/** Nur Admins. */
export async function saveCustomerFile(value: CustomerFile): Promise<CustomerFile> {
  const body = await parsed<{ customer_file: CustomerFile }>(await apiFetch('/api/crm/settings', json('PUT', { customer_file: value })));
  cached = Promise.resolve(body.customer_file);
  return body.customer_file;
}

export async function loadOrganizationStates(organizationId: string): Promise<OrganizationStates> {
  return parsed<OrganizationStates>(await apiFetch(`/api/crm/organizations/${encodeURIComponent(organizationId)}/states`));
}

export async function setOrganizationState(
  organizationId: string,
  companyId: string,
  patch: Partial<Pick<CompanyState, 'status' | 'source' | 'assigned_to_id' | 'contact_id'>>
): Promise<OrganizationStates> {
  return parsed<OrganizationStates>(
    await apiFetch(
      `/api/crm/organizations/${encodeURIComponent(organizationId)}/states/${encodeURIComponent(companyId)}`,
      json('PUT', patch)
    )
  );
}
