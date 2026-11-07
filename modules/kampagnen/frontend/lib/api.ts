/**
 * Herkunft der Organisationen (je Einsendung) über `/api/db` (nur lesen), Formulare über `/api/kampagnen/forms`
 * (nur Administratoren - der Schlüssel des Webhooks steht in der Adresse).
 */

import { db } from '#core/api/db.ts';
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';
import type { Attribution, CampaignOverview, FormHook, FormsOverview } from '../types';

export async function loadAttributionPage(
  state: TableState,
  config: TableConfig
): Promise<{ rows: Attribution[]; total: number }> {
  const result = await applySteps(db.from('kampagnen_attributions').select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Attribution[], total: result.count ?? result.data.length };
}

/**
 * Die Herkunft einer Organisation (seit CRM 0.7 hängt sie an ihr), älteste zuerst - eine Abfrage
 * über `/api/db`, die dieselben Rechte prüft wie überall (`kampagnen.analytics`).
 */
export async function loadOrganizationAttributions(organizationId: string): Promise<Attribution[]> {
  const result = await db
    .from('kampagnen_attributions')
    .select('*')
    .eq('organization_id', organizationId)
    .order('created_at');
  if (result.error) throw new Error(result.error.message);
  return result.data as Attribution[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/kampagnen${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadOverview = (days: number, by: 'campaign' | 'source') =>
  call<CampaignOverview>(`/overview?days=${days}&by=${by}`);


export const loadForms = () => call<FormsOverview>('/forms');
export const createForm = (values: Partial<FormHook> & { secret?: string; company_id?: string }) => call<FormHook>('/forms', 'POST', values);
export const updateForm = (id: string, values: Partial<FormHook> & { secret?: string }) =>
  call<FormHook>(`/forms/${id}`, 'PATCH', values);
export const rotateToken = (id: string) => call<FormHook>(`/forms/${id}/token`, 'POST');
export const deleteForm = (id: string) => call<{ deleted: boolean }>(`/forms/${id}`, 'DELETE');
