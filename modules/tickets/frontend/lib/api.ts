/**
 * Lesen und Schreiben der Tickets. Tickets über `/api/db`; Kommentare über
 * `/api/tickets/{id}/comments`, weil der Verlauf dort nur lesbar ist.
 */

import { db } from '#core/api/db.ts';
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';
import type { TeamMember, Ticket, TicketEvent } from '../types';

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadTeam(): Promise<Map<number, TeamMember>> {
  const rows = unwrap(await db.from('team_members').select('*').order('username')) as TeamMember[];
  return new Map(rows.map((m) => [m.id, m]));
}

export async function loadTicketPage(state: TableState, config: TableConfig): Promise<{ rows: Ticket[]; total: number }> {
  const result = await applySteps(db.from('tickets_tickets').select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Ticket[], total: result.count ?? result.data.length };
}

/** So viele Tickets zeigt die Seite einer Organisation je Teil (offen, erledigt) - der Rest in der Liste. */
export const ORGANIZATION_TICKETS = 50;

/**
 * Die offenen bzw. erledigten Tickets einer Organisation, die neuesten zuerst, höchstens
 * `ORGANIZATION_TICKETS`, mit der Zahl aller (Ticket 1.0: eine Organisation mit 5 000 Tickets lud
 * sonst alle).
 */
export async function loadOrganizationTickets(organizationId: string, done = false): Promise<{ rows: Ticket[]; total: number }> {
  const base = db.from('tickets_tickets').select('*', { count: 'exact' }).eq('organization_id', organizationId);
  const result = await (done ? base.eq('status', 'done') : base.neq('status', 'done'))
    .order('updated_at', { ascending: false })
    .limit(ORGANIZATION_TICKETS);
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Ticket[], total: result.count ?? result.data.length };
}

export async function loadTicket(id: string): Promise<{ ticket: Ticket; events: TicketEvent[] } | null> {
  const [ticket, events] = await Promise.all([
    db.from('tickets_tickets').select('*').eq('id', id).maybeSingle(),
    db.from('tickets_events').select('*').eq('ticket_id', id).order('created_at')
  ]);
  if (!ticket.data) return null;
  return { ticket: ticket.data as Ticket, events: unwrap(events) as TicketEvent[] };
}

/** Eine Organisation zur Auswahl - Name und Kennung. */
export interface OrganizationChoice {
  id: string;
  name: string;
  display_id: string;
}

/**
 * Name einer Organisation für den Filter-Chip der Liste - `null`, wenn es sie nicht gibt oder das
 * Konto sie nicht sieht (dann bleibt die Liste ohnehin leer).
 */
export async function loadOrganizationName(id: string): Promise<{ id: string; name: string } | null> {
  const result = await db.from('crm_organizations').select('id,name').eq('id', id).limit(1);
  if (result.error) return null;
  return ((result.data as { id: string; name: string }[])[0]) ?? null;
}

/** Organisationen aus dem CRM suchen - für „Neues Ticket“ ohne feste Organisation. */
export async function searchOrganizations(text: string): Promise<OrganizationChoice[]> {
  return unwrap(
    await db.from('crm_organizations').select('id,name,display_id').search(text).order('name').limit(8)
  ) as OrganizationChoice[];
}

export async function createTicket(row: Partial<Ticket>): Promise<Ticket> {
  return (unwrap(await db.from('tickets_tickets').insert(row).select()) as Ticket[])[0];
}

export async function updateTicket(id: string, patch: Partial<Ticket>): Promise<Ticket> {
  return (unwrap(await db.from('tickets_tickets').update(patch).eq('id', id).select()) as Ticket[])[0];
}

export async function deleteTicket(id: string): Promise<void> {
  unwrap(await db.from('tickets_tickets').delete().eq('id', id));
}

export async function addComment(ticketId: string, body: string, isPublic = false): Promise<TicketEvent> {
  const response = await apiFetch(`/api/tickets/${ticketId}/comments`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ body, public: isPublic })
  });
  const data = await readJson<TicketEvent>(response);
  if (!response.ok || !data) throw new Error(failureMessage(response, data));
  return data;
}

/** Ein Anhang, wie `/api/tickets/{id}/attachments` ihn liefert (Ticket 0.4). */
export interface TicketAttachment {
  id: string;
  event_id: string;
  name: string;
  size: number;
  content_type: string;
  url: string;
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, init);
  const data = await readJson<T>(response);
  if (!response.ok || !data) throw new Error(failureMessage(response, data));
  return data;
}

export const loadAttachments = (ticketId: string) => call<TicketAttachment[]>(`/api/tickets/${ticketId}/attachments`);

/** Dateien an einen Eintrag - ohne `eventId` an das Anlegen. Kein `Content-Type`: den setzt der Browser. */
export function uploadAttachments(ticketId: string, files: File[], eventId = ''): Promise<TicketAttachment[]> {
  const form = new FormData();
  for (const file of files) form.append('files', file);
  if (eventId) form.append('event_id', eventId);
  return call<TicketAttachment[]>(`/api/tickets/${ticketId}/attachments`, {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
    body: form
  });
}

export const deleteAttachment = (id: string) =>
  call<{ ok: boolean }>(`/api/tickets/attachments/${id}`, { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } });

// --- Fristen (Ticket 0.5) ---

import type { SlaOverview, SlaSettings } from './sla';

/** Die Fristen, wie Ampel und Einstellungen sie brauchen (je Unternehmen, Stufe 6). */
export interface SlaScoped extends SlaSettings {
  company_id: string | null;
  /** Hat das Unternehmen eigene Fristen? */
  own: boolean;
  own_companies?: string[];
  /** Darf das Konto die Fristen für alle ändern (gehört es zu allen Unternehmen)? */
  shared_allowed?: boolean;
  /** Nach dem Speichern: rechnet der Zeitplan die Fälligkeiten (viele offene Tickets, Ticket 1.0)? */
  refresh_queued?: boolean;
}

async function slaCall<T>(url: string, method: 'GET' | 'PUT' | 'DELETE', body?: unknown): Promise<T> {
  const response = await apiFetch(url, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: body ? JSON.stringify(body) : undefined
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const companyQuery = (company: string) => (company ? `?company_id=${encodeURIComponent(company)}` : '');

/** Für die Ampel: die gemeinsamen Fristen und die eigenen der sichtbaren Unternehmen. */
export const loadSla = () => slaCall<SlaOverview>('/api/tickets/sla', 'GET');
/** Zum Einstellen: `company` leer für alle, sonst ein Unternehmen. */
export const loadSlaSettings = (company: string) => slaCall<SlaScoped>(`/api/tickets/sla/settings${companyQuery(company)}`, 'GET');
export const saveSla = (company: string, settings: SlaSettings) =>
  slaCall<SlaScoped>('/api/tickets/sla', 'PUT', { ...settings, company_id: company || null });
/** Ein Unternehmen nimmt wieder die Fristen für alle. */
export const useSharedSla = (company: string) => slaCall<SlaScoped>(`/api/tickets/sla${companyQuery(company)}`, 'DELETE');

// --- Formulare der Webseite (Ticket 0.5) ---

export interface TicketForm {
  id: string;
  name: string;
  priority: string;
  has_secret: boolean;
  received_count: number;
  last_received_at: string | null;
  last_error: string;
  webhook_url: string;
  /** Das Unternehmen, in dem die Tickets des Formulars landen (Core 1.3.5). */
  company_id?: string;
  company_name?: string;
}

async function formsCall<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/tickets/webforms/forms${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadForms = async () => (await formsCall<{ forms: TicketForm[] }>('')).forms;
export const createForm = (name: string, priority: string, companyId = '') =>
  formsCall<TicketForm>('', 'POST', { name, priority, ...(companyId ? { company_id: companyId } : {}) });
export const updateForm = (id: string, values: { priority?: string; secret?: string }) =>
  formsCall<TicketForm>(`/${encodeURIComponent(id)}`, 'PATCH', values);
export const rotateForm = (id: string) => formsCall<TicketForm>(`/${encodeURIComponent(id)}/token`, 'POST');
export const deleteForm = (id: string) => formsCall<{ ok: boolean }>(`/${encodeURIComponent(id)}`, 'DELETE');

/** Wie viele Tickets mir zugeteilt und noch zu tun sind (offen, in Arbeit) - `null`, wenn es nicht geht. */
export async function countMineOpen(userId: number): Promise<number | null> {
  const { count, error } = (await db
    .from('tickets_tickets')
    .select('*', { count: 'exact', head: true })
    .eq('assigned_to_id', userId)
    .in('status', ['open', 'in_progress'])) as { count?: number; error: unknown };
  return error ? null : (count ?? 0);
}

// --- Support im Team (Ticket 0.6) ---

export interface Category {
  key: string;
  label: string;
}

export interface RoutingRule {
  category: string;
  queue: string;
  assign_to: number | null;
}

/** Automatisch zuteilen (Ticket 0.7): Betreuer der Organisation, reihum in diesen Warteschlangen. */
export interface RoutingAssign {
  organization_owner: boolean;
  round_robin: string[];
}

export interface Routing {
  categories: Category[];
  queues: string[];
  rules: RoutingRule[];
  assign?: RoutingAssign;
}

export interface RoutingOverview extends Routing {
  companies?: Record<string, Routing>;
}

export interface Scoped {
  company_id: string | null;
  own: boolean;
  own_companies?: string[];
  shared_allowed?: boolean;
}

export interface TicketTemplate {
  id: string;
  name: string;
  shortcut: string;
  body: string;
  /** Der Text auf Englisch (Ticket 0.7) - für Kontakte, die Englisch sprechen. */
  body_en?: string;
  /** Ein eigener Baustein des Kontos (Ticket 0.7). */
  personal?: boolean;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

/** Kategorien und Warteschlangen, die für ein Ticket gelten: die seines Unternehmens, sonst die für alle. */
export function routingFor(overview: RoutingOverview | null, company: string | null | undefined): Routing {
  const empty = { categories: [], queues: [], rules: [] };
  if (!overview) return empty;
  return (company && overview.companies?.[company]) || overview;
}

export const loadRouting = () => call<RoutingOverview>('/api/tickets/routing');
export const loadRoutingSettings = (company: string) => call<Routing & Scoped>(`/api/tickets/routing/settings${companyQuery(company)}`);
export const saveRouting = (company: string, routing: Routing) =>
  call<Routing & Scoped>('/api/tickets/routing', json('PUT', { ...routing, company_id: company || null }));
export const useSharedRouting = (company: string) =>
  call<Routing & Scoped>(`/api/tickets/routing${companyQuery(company)}`, json('DELETE'));

export const loadTemplateSettings = (company: string) =>
  call<{ items: TicketTemplate[] } & Scoped>(`/api/tickets/templates/settings${companyQuery(company)}`);
export const saveTemplates = (company: string, items: TicketTemplate[]) =>
  call<{ items: TicketTemplate[] } & Scoped>('/api/tickets/templates', json('PUT', { items, company_id: company || null }));
export const useSharedTemplates = (company: string) =>
  call<{ items: TicketTemplate[] } & Scoped>(`/api/tickets/templates${companyQuery(company)}`, json('DELETE'));
/** Die Bausteine, die für dieses Ticket gelten (des Unternehmens, dahinter die eigenen), und die Sprache des Kontakts. */
export const loadTicketTemplates = (ticketId: string) =>
  call<{ items: TicketTemplate[]; language: string }>(`/api/tickets/${ticketId}/templates`);
/** Die eigenen Bausteine (Ticket 0.7) - nur das eigene Konto. */
export const loadPersonalTemplates = async () => (await call<{ items: TicketTemplate[] }>('/api/tickets/templates/mine')).items;
export const savePersonalTemplates = async (items: TicketTemplate[]) =>
  (await call<{ items: TicketTemplate[] }>('/api/tickets/templates/mine', json('PUT', { items }))).items;
/** Den Text eines Bausteins mit den Werten des Tickets - schreibt nichts. */
export const renderTemplate = async (ticketId: string, templateId: string) =>
  (await call<{ text: string }>(`/api/tickets/${ticketId}/templates/${encodeURIComponent(templateId)}/render`, json('POST'))).text;

export interface NotifySettings {
  assigned: boolean;
  reply: boolean;
  due: boolean;
  /** Abwesend (Ticket 0.7): reihum keine neuen Tickets. */
  away?: boolean;
}

export const loadNotifySettings = () => call<NotifySettings>('/api/tickets/notifications');
export const saveNotifySettings = (settings: Partial<NotifySettings>) =>
  call<NotifySettings>('/api/tickets/notifications', json('PUT', settings));

export interface MergePreview {
  source: { id: string; number: string; title: string; organization_name: string };
  target: { id: string; number: string; title: string; organization_name: string };
  moves: Record<string, number>;
  blocked: string[];
  /** Danach lesen andere Kunden den Verlauf im Portal - eigens bestätigen. */
  portal: boolean;
  lost: string[];
}

export const previewMerge = (sourceId: string, targetId: string) =>
  call<MergePreview>('/api/tickets/merge/preview', json('POST', { source_id: sourceId, target_id: targetId }));
export const mergeTickets = (sourceId: string, targetId: string, confirmed: { portal: boolean; loss: boolean }) =>
  call<{ target: string; number: string }>(
    '/api/tickets/merge',
    json('POST', {
      source_id: sourceId,
      target_id: targetId,
      confirm: true,
      confirm_portal: confirmed.portal,
      confirm_loss: confirmed.loss
    })
  );

/** Wohin eine alte Kennung nach dem Zusammenführen führt - `null`, wenn nirgends hin. */
export async function resolveTicket(value: string): Promise<string | null> {
  const response = await apiFetch(`/api/tickets/resolve/${encodeURIComponent(value)}`);
  if (!response.ok) return null;
  return (await readJson<{ ticket_id: string }>(response))?.ticket_id ?? null;
}

/** Tickets zum Zusammenführen suchen - dieselbe Organisation, nicht das Ticket selbst. */
export async function searchTickets(text: string, exclude: string): Promise<Ticket[]> {
  let query = db.from('tickets_tickets').select('*');
  if (text.trim()) query = query.search(text);
  return (unwrap(await query.neq('id', exclude).order('updated_at', { ascending: false }).limit(8)) as Ticket[]);
}

// --- Aufteilen (Ticket 0.7) ---

export interface SplitPreview {
  source: { id: string; number: string; title: string };
  moves: { events: number; attachments: number; public: number };
  blocked: string[];
  /** Dieselben Kunden lesen die öffentlichen Antworten im neuen Ticket. */
  portal: boolean;
}

export const previewSplit = (ticketId: string, eventIds: string[]) =>
  call<SplitPreview>('/api/tickets/split/preview', json('POST', { ticket_id: ticketId, event_ids: eventIds }));
export const splitTicket = (ticketId: string, eventIds: string[], title: string, description = '') =>
  call<{ target: string; number: string; moved: { events: number; attachments: number } }>(
    '/api/tickets/split',
    json('POST', { ticket_id: ticketId, event_ids: eventIds, title, description })
  );

// --- Massenänderung (Ticket 0.7) ---

/** Ein Feld für alle ausgewählten Tickets - über `/api/db`, mit denselben Prüfungen wie einzeln (in einem Rutsch). */
export async function updateTickets(ids: string[], patch: Partial<Ticket>): Promise<void> {
  if (!ids.length) return;
  unwrap(await db.from('tickets_tickets').update(patch).in('id', ids));
}
