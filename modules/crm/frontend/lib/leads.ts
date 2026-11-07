import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Eine Person anlegen (`POST /api/crm/people`): Organisation und Kontakt in einem Zug; Status, Quelle und
 * zuständig gehen an die Organisation (seit CRM 0.9 ohne Lead), die Notiz an den Kontakt.
 */

export interface PersonLeadDraft {
  first_name: string;
  last_name: string;
  company: string;
  role?: string;
  email?: string;
  phone?: string;
  linkedin_url?: string;
  status?: string;
  source?: string;
  assigned_to_id?: string | null;
  notes?: string;
  /** Zusatzfelder des Kontakts (`x_…`, Core 1.3.4). */
  custom?: Record<string, unknown>;
  /** Zusatzfelder der Firma - nur, wenn sie neu angelegt wird. */
  organization_custom?: Record<string, unknown>;
  /** Das Unternehmen unter „Alle“ (CRM 0.8) - leer: das Haupt-Unternehmen. */
  company_id?: string;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export const createPersonLead = async (draft: PersonLeadDraft) =>
  parsed<{ organization_id: string; contact_id: string }>(await apiFetch('/api/crm/people', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }, body: JSON.stringify(draft) }));
