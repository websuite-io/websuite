/**
 * Lesen und Schreiben des CRM - eine Stelle, damit die Seiten nur noch fragen.
 *
 * Alle Tabellen sind gemeinsam; ein `eq('user_id', …)` wie bei den Skripten
 * wäre hier ein Filter auf „von mir angelegt" und gehört nicht hinein.
 */

import { db } from '#core/api/db.ts';
import { apiFetch, readJson } from '#core/api/http.ts';
import type { Activity, Contact, Organization, TeamMember } from '../types';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';

type Row = Record<string, unknown>;

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadTeam(): Promise<Map<number, TeamMember>> {
  const rows = unwrap(await db.from('team_members').select('*').order('username')) as TeamMember[];
  return new Map(rows.map((m) => [m.id, m]));
}

/** Eine Seite einer Liste am Server - Suche, Filter, Sortierung und Blättern aus der Datentabelle. */
export async function loadPage<T>(table: string, state: TableState, config: TableConfig): Promise<{ rows: T[]; total: number }> {
  const result = await applySteps(db.from(table).select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as T[], total: result.count ?? result.data.length };
}

export async function loadOrganizations(q = ''): Promise<Organization[]> {
  let query = db.from('crm_organizations').select('*').order('name').limit(500);
  if (q.trim()) query = query.search(q);
  return unwrap(await query) as Organization[];
}

export async function loadOrganization(id: string) {
  const [org, contacts, activities] = await Promise.all([
    db.from('crm_organizations').select('*').eq('id', id).maybeSingle(),
    db.from('crm_contacts').select('*').eq('organization_id', id).order('last_name'),
    db.from('crm_activities').select('*').eq('organization_id', id).order('occurred_at', { ascending: false })
  ]);
  if (!org.data) return null;
  return {
    organization: org.data as Organization,
    contacts: unwrap(contacts) as Contact[],
    activities: unwrap(activities) as Activity[]
  };
}

/** Ein Kontakt mit seiner Organisation - deren Status gilt seit CRM 0.7 auch für ihn. */
export async function loadContact(id: string) {
  const [contact, activities] = await Promise.all([
    db.from('crm_contacts').select('*').eq('id', id).maybeSingle(),
    db.from('crm_activities').select('*').eq('contact_id', id).order('occurred_at', { ascending: false })
  ]);
  if (!contact.data) return null;
  const { data: organization } = await db.from('crm_organizations').select('*').eq('id', (contact.data as Contact).organization_id).maybeSingle();
  return {
    contact: contact.data as Contact,
    organization: (organization ?? null) as Organization | null,
    activities: unwrap(activities) as Activity[]
  };
}

export async function create<T>(table: string, row: Row): Promise<T> {
  const data = unwrap(await db.from(table).insert(row).select());
  return (data as T[])[0];
}

export async function update<T>(table: string, id: string, patch: Row): Promise<T> {
  const data = unwrap(await db.from(table).update(patch).eq('id', id).select());
  return (data as T[])[0];
}

/** Dieselbe Änderung an vielen Zeilen - für die Sammelaktionen der Liste. */
export async function updateMany(table: string, ids: string[], patch: Row): Promise<void> {
  if (!ids.length) return;
  unwrap(await db.from(table).update(patch).in('id', ids));
}

export async function remove(table: string, id: string): Promise<void> {
  unwrap(await db.from(table).delete().eq('id', id));
}

/**
 * Die Organisation zu einer alten Lead-Kennung (seit CRM 0.9 gibt es keine Leads mehr; der Server
 * schaut in `LeadAlias`). `null`, wenn die Kennung unbekannt ist.
 */
export async function organizationOfLead(leadId: string): Promise<string | null> {
  const response = await apiFetch(`/api/crm/lead-aliases/${encodeURIComponent(leadId)}`);
  if (!response.ok) return null;
  const data = await readJson<{ organization_id?: string }>(response);
  return data?.organization_id ?? null;
}
