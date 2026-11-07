/** Die Endpunkte der Erweiterung - `/api/tickets/deck` (`backend/api.py`), nur für Administratoren. */

import { csrfToken } from '#core/api/csrf.ts';
import { db } from '#core/api/db.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export type Status = 'open' | 'in_progress' | 'waiting' | 'done';

export interface DeckLabel {
  label_id: number;
  title: string;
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

export interface DeckSettings {
  /** Wem diese Konfiguration gehört (Core 1.3.5, Stufe 6) - je Unternehmen eine. */
  company_id: string;
  company_name?: string;
  /** Alle sichtbaren Unternehmen mit Stand - ab zweien zeigt die Seite den Umschalter. */
  companies: CompanyState[];
  connection_id: string;
  board_id: number | null;
  board_title: string;
  stack_status: Record<string, Status>;
  inbox_stack_id: number | null;
  interval_minutes: number;
  /** Nur Karten mit diesem Label sind Kundentickets („Kundenfeedback“). */
  ticket_label_id: number | null;
  /** Karten mit diesem Label gelten als erledigt („Storniert“). */
  cancelled_label_id: number | null;
  /** Feld aus NocoDB, dessen Wert der Name des Kunden-Labels ist (`Organisations-URL`). */
  label_field: string;
  /** Unterordner im Nextcloud-Ordner des Kunden für Anhänge (Vorgabe `Inbox`, leer: der Ordner selbst). */
  attachment_folder: string;
  last_sync_at: string | null;
  last_error: string;
  last_report: { cards?: number; created?: number; updated?: number; comments?: number; closed?: number; sent?: number };
  pending: number;
  /** Davon Anhänge - sie gehen in einer eigenen Aufgabe hinaus, jede Minute. */
  pending_attachments: number;
  labels: DeckLabel[];
  statuses: Status[];
}

export interface DeckBoard {
  boards: { id: number; title: string }[];
  stacks: { id: number; title: string; cards: number; suggested: Status }[];
  /** `suggested`: die Organisation, deren Slug aus NocoDB so heisst. */
  labels: { id: number; title: string; color: string; suggested: string | null }[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/tickets/deck${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const company = (companyId?: string, first = '?') => (companyId ? `${first}company_id=${encodeURIComponent(companyId)}` : '');

/** Ohne Unternehmen: das gewählte der Sitzung, unter „Alle“ das erste. */
export const loadDeckSettings = (companyId?: string) => call<DeckSettings>(`/settings${company(companyId)}`);
export const saveDeckSettings = (
  values: Omit<Partial<DeckSettings>, 'labels' | 'companies'> & { labels?: Partial<DeckLabel>[] }
) => call<DeckSettings>('/settings', 'PUT', values);
export const loadBoard = (connectionId: string, boardId: number | null, companyId?: string) =>
  call<DeckBoard>(
    `/board?connection_id=${encodeURIComponent(connectionId)}${boardId ? `&board_id=${boardId}` : ''}${company(companyId, '&')}`
  );
/** Mit Unternehmen nur dessen Board, sonst alle sichtbaren. */
export const syncNow = (companyId?: string) =>
  call<DeckSettings & { run: { state: string; result?: string; error?: string } }>(`/sync${company(companyId)}`, 'POST');

/** Die Organisationen des CRM zum Zuordnen - nach Namen. */
export async function loadOrganizations(): Promise<{ id: string; name: string }[]> {
  const result = await db.from('crm_organizations').select('*').order('name').limit(1000);
  if (result.error) throw new Error(result.error.message);
  return (result.data as { id: string; name: string }[]).map((o) => ({ id: o.id, name: o.name }));
}
