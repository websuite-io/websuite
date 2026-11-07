import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Die Entwürfe der KI am Ticket (KI 0.3) - Gegenstück: `backend/api.py`. */

export interface ReplyDraft {
  id: number;
  /** `pending`: die Aufgabe schreibt noch; `draft`: fertig. */
  status: 'pending' | 'draft';
  text: string;
  created_at: string;
  updated_at: string;
}

export interface TicketsKiSettings {
  auto_suggest: boolean;
  /** Je Unternehmen (Ticket 0.7): für wen die Einstellung gilt, ob es eine eigene hat. */
  company_id?: string | null;
  own?: boolean;
  own_companies?: string[];
  shared_allowed?: boolean;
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

const drafts = (ticketId: string) => `/api/tickets-ki/drafts/${encodeURIComponent(ticketId)}`;

export const loadDraft = async (ticketId: string) => (await call<{ draft: ReplyDraft | null }>(drafts(ticketId))).draft;
export const acceptDraft = (ticketId: string) => call<{ text: string }>(`${drafts(ticketId)}/accept`, 'POST');
export const discardDraft = (ticketId: string) => call<{ ok: boolean }>(`${drafts(ticketId)}/discard`, 'POST');
const companyQuery = (company: string) => (company ? `?company_id=${encodeURIComponent(company)}` : '');
/** `company` leer: für alle, sonst für dieses Unternehmen (Ticket 0.7). */
export const loadTicketsKiSettings = (company = '') => call<TicketsKiSettings>(`/api/tickets-ki/settings${companyQuery(company)}`);
export const saveTicketsKiSettings = (company: string, values: { auto_suggest: boolean }) =>
  call<TicketsKiSettings>('/api/tickets-ki/settings', 'PUT', { ...values, company_id: company || null });
/** Ein Unternehmen nimmt wieder die Einstellung für alle. */
export const useSharedTicketsKiSettings = (company: string) =>
  call<TicketsKiSettings>(`/api/tickets-ki/settings${companyQuery(company)}`, 'DELETE');
