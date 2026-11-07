import { db } from '#core/api/db.ts';
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Die Wege der Zufriedenheit - Gegenstück: `backend/api.py`. */

export interface LinkState {
  state: 'open' | 'rated' | 'invalid';
  number?: string;
  title?: string;
}

export interface PortalState {
  state: 'not_done' | 'open' | 'rated';
  score?: number;
  comment?: string;
}

export interface Rating {
  id: string;
  ticket_id: string;
  created_at: string;
  sent_to: string;
  score: number | null;
  comment: string;
  rated_at: string | null;
  via: '' | 'mail' | 'portal';
}

async function post<T>(url: string, body: unknown): Promise<T> {
  const response = await apiFetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(body)
  });
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

/** Ohne Anmeldung: holt erst den CSRF-Keks (wie die Anmeldeseite), dann prüft es den Link. */
export async function checkLink(token: string): Promise<LinkState> {
  await apiFetch('/api/auth/config').catch(() => null);
  return post<LinkState>('/api/tickets-zufriedenheit/link/check', { token });
}

export const rateByLink = (token: string, score: number, comment: string) =>
  post<{ state: string }>('/api/tickets-zufriedenheit/link', { token, score, comment });

export async function loadPortalRating(ticketId: string): Promise<PortalState> {
  const response = await apiFetch(`/api/tickets-zufriedenheit/portal/tickets/${encodeURIComponent(ticketId)}`);
  const data = await readJson<PortalState>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data;
}

export const ratePortal = (ticketId: string, score: number, comment: string) =>
  post<PortalState>(`/api/tickets-zufriedenheit/portal/tickets/${encodeURIComponent(ticketId)}`, { score, comment });

/** Für das Team: die Bewertung eines Tickets über `/api/db` - `null`, wenn es keine gibt. */
export async function loadTicketRating(ticketId: string): Promise<Rating | null> {
  const result = await db.from('tickets_zufriedenheit_ratings').select('*').eq('ticket_id', ticketId).maybeSingle();
  if (result.error) throw new Error(result.error.message);
  return (result.data as Rating | null) ?? null;
}
