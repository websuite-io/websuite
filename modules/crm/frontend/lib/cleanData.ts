/**
 * Saubere Daten (CRM 0.8): Dubletten, Zusammenführen und Wiedervorlagen - die Wege zum Server.
 * Dubletten und Zusammenführen über `/api/crm/…` (`backend/api.py`), Wiedervorlagen über `/api/db`.
 */

import { csrfToken } from '#core/api/csrf.ts';
import { db } from '#core/api/db.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { FollowUp } from '../types';

export type DuplicateReason = 'email' | 'name' | 'phone' | 'domain';

export interface OrganizationBrief {
  id: string;
  name: string;
  display_id: string;
  city: string;
  email?: string;
  website?: string;
  status: string;
  company_id: string | null;
}

export interface DuplicatePair {
  score: number;
  reasons: DuplicateReason[];
  a: OrganizationBrief;
  b: OrganizationBrief;
}

export interface DuplicateHit extends OrganizationBrief {
  score: number;
  reasons: DuplicateReason[];
}

export interface MergeField {
  field: string;
  label?: string;
  custom?: boolean;
  options: { organization_id: string; value: unknown }[];
  choice: string;
}

export interface MergePreview {
  target: OrganizationBrief & { created_at: string | null };
  sources: (OrganizationBrief & { created_at: string | null })[];
  fields: MergeField[];
  moving: { contacts: number; activities: number };
  others: { kind: string; label: string; count: number }[];
  dropped: { kind: string; label: string; count: number }[];
  /** Was das Konto nicht mitziehen darf - dann kein Zusammenführen. */
  blocked: { kind: string; label: string; reason: string }[];
  /** Zugänge im Kunden-Portal bei Beteiligten - eigene Bestätigung. */
  portal: { kind: string; label: string; count: number }[];
  total: number;
  fresh_login: boolean;
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await apiFetch(`/api/crm${path}`, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || parsed === null) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const post = <T>(path: string, body: unknown) =>
  call<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(body)
  });

export const loadDuplicates = (organizationId = '') =>
  call<{ items: DuplicatePair[] }>(`/duplicates${organizationId ? `?organization_id=${encodeURIComponent(organizationId)}` : ''}`).then(
    (r) => r.items
  );

export const checkDuplicates = (values: Record<string, unknown>) =>
  post<{ items: DuplicateHit[] }>('/duplicates/check', values).then((r) => r.items);

export const dismissDuplicate = (first: string, second: string) => post('/duplicates/dismiss', { first, second });

export const previewMerge = (targetId: string, sourceIds: string[]) =>
  post<MergePreview>('/merge/preview', { target_id: targetId, source_ids: sourceIds });

export const mergeOrganizations = (
  targetId: string,
  sourceIds: string[],
  choices: Record<string, string>,
  confirmed: { loss: boolean; portal: boolean } = { loss: false, portal: false }
) =>
  post<{ target: string; moved: Record<string, number>; dropped: Record<string, number> }>('/merge', {
    target_id: targetId,
    source_ids: sourceIds,
    choices,
    confirm: true,
    confirm_loss: confirmed.loss,
    confirm_portal: confirmed.portal
  });

/** Wohin eine alte Kennung führt (zusammengeführt) - `null`, wenn nirgends. */
export async function resolveOrganization(id: string): Promise<string | null> {
  const response = await apiFetch(`/api/crm/organizations/${encodeURIComponent(id)}/resolve`);
  if (!response.ok) return null;
  return (await readJson<{ organization_id?: string }>(response))?.organization_id ?? null;
}

/** Die Werte eines Felds der Vorschau als Text. */
export function fieldValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '–';
  return String(value);
}

// --- Wiedervorlagen ---------------------------------------------------------------------------

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

/** Das Ende des heutigen Tags in der Zeitzone des Browsers, als ISO-Zeit. */
export function endOfToday(now = new Date()): string {
  const end = new Date(now);
  end.setHours(24, 0, 0, 0);
  return end.toISOString();
}

export type FollowUpBucket = 'overdue' | 'today' | 'later' | 'done';

/** Überfällig (vor heute), heute, später - nach der Zeitzone des Browsers. */
export function bucketOf(followUp: Pick<FollowUp, 'due_at' | 'done_at'>, now = new Date()): FollowUpBucket {
  if (followUp.done_at) return 'done';
  const start = new Date(now);
  start.setHours(0, 0, 0, 0);
  const due = new Date(followUp.due_at).getTime();
  if (due < start.getTime()) return 'overdue';
  if (due < new Date(endOfToday(now)).getTime()) return 'today';
  return 'later';
}

export async function loadFollowUps(options: { organizationId?: string; assignedTo?: number; open?: boolean; limit?: number }) {
  let query = db.from('crm_followups').select('*').order('due_at').limit(options.limit ?? 500);
  if (options.organizationId) query = query.eq('organization_id', options.organizationId);
  if (options.assignedTo !== undefined) query = query.eq('assigned_to_id', options.assignedTo);
  if (options.open) query = query.eq('done_at', null);
  return unwrap(await query) as FollowUp[];
}

export async function countDueFollowUps(assignedTo: number): Promise<number | null> {
  const { count, error } = (await db
    .from('crm_followups')
    .select('*', { count: 'exact', head: true })
    .eq('assigned_to_id', assignedTo)
    .eq('done_at', null)
    .lt('due_at', endOfToday())
    .limit(1)) as { count?: number; error: unknown };
  return error ? null : (count ?? 0);
}

export async function saveFollowUp(row: Partial<FollowUp> & { organization_id: string }, id?: string): Promise<FollowUp> {
  const result = id
    ? await db.from('crm_followups').update(row).eq('id', id).select()
    : await db.from('crm_followups').insert(row).select();
  return (unwrap(result) as FollowUp[])[0];
}

export async function setFollowUpDone(id: string, done: boolean): Promise<FollowUp> {
  return saveFollowUp({ done_at: done ? new Date().toISOString() : null } as FollowUp & { organization_id: string }, id);
}

export async function deleteFollowUp(id: string): Promise<void> {
  unwrap(await db.from('crm_followups').delete().eq('id', id));
}

/** `datetime-local` (Ortszeit des Browsers) <-> ISO-Zeit am Server. */
export function toLocalInput(iso: string | null): string {
  if (!iso) return '';
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function fromLocalInput(value: string): string {
  return new Date(value).toISOString();
}

/** Vorschläge für die Fälligkeit: morgen, in drei Tagen, in einer Woche - jeweils 9 Uhr Ortszeit. */
export function dueIn(days: number, now = new Date()): string {
  const date = new Date(now);
  date.setDate(date.getDate() + days);
  date.setHours(9, 0, 0, 0);
  return toLocalInput(date.toISOString());
}
