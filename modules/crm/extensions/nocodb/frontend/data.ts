/** Die gespiegelten NocoDB-Tabellen - Typen und Lesen über `/api/db` (nur lesen, gepflegt vom Import). */

import { db } from '#core/api/db.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

/** Ein gespiegelter Datensatz einer anderen NocoDB-Tabelle an einer Organisation, mit der Person (seit CRM 0.9 ohne Lead) - nur lesen. */
export interface ExternalLink {
  id: string;
  organization_id: string;
  organization_name: string;
  contact_id: string | null;
  record_id: string;
  record_table: string;
  record_title: string;
  record_data: Record<string, unknown>;
  record_external_id: string;
  contact_first_name: string;
  contact_last_name: string;
}

/** Eine Spalte einer NocoDB-Tabelle: Name, Typ (`uidt` von NocoDB), Optionen einer Auswahl. */
export interface ExternalColumn {
  title: string;
  type: string;
  options?: string[];
}

/** Eine gespiegelte NocoDB-Tabelle: Spalten in der Reihenfolge von NocoDB. */
export interface ExternalTable {
  id: string;
  external_id: string;
  name: string;
  /** Anzeigename aus den Einstellungen; leer heisst: `name`. */
  label: string;
  in_sidebar: boolean;
  columns: ExternalColumn[];
  rows: number;
  position: number;
}

/** Eine Zeile einer gespiegelten NocoDB-Tabelle - nur lesen. */
export interface ExternalRecord {
  id: string;
  external_id: string;
  table: string;
  title: string;
  data: Record<string, unknown>;
}

/** Die gespiegelten NocoDB-Datensätze (Sales, Projekte, Tickets …) einer Organisation. */
export async function loadExternalLinks(organizationId: string): Promise<ExternalLink[]> {
  return unwrap(await db.from('crm_external_links').select('*').eq('organization_id', organizationId)) as ExternalLink[];
}

/** Die gespiegelten NocoDB-Tabellen, in der Reihenfolge von NocoDB. */
export async function loadExternalTables(): Promise<ExternalTable[]> {
  return unwrap(await db.from('crm_external_tables').select('*').order('position')) as ExternalTable[];
}

export async function loadExternalTable(name: string): Promise<ExternalTable | null> {
  const { data } = await db.from('crm_external_tables').select('*').eq('name', name).maybeSingle();
  return (data as ExternalTable) ?? null;
}

/** Eine Seite einer NocoDB-Tabelle - gefiltert am Server, auch in den Feldern (`data.<Feld>`). */
export async function loadExternalPage(name: string, state: TableState, config: TableConfig) {
  const query = db.from('crm_external_records').select('*', { count: 'exact' }).eq('table', name);
  const result = await applySteps(query, toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as ExternalRecord[], total: result.count ?? result.data.length };
}

/** Welche Leads an diesem Datensatz hängen. */
export async function loadRecordLeads(recordId: string): Promise<ExternalLink[]> {
  return unwrap(await db.from('crm_external_links').select('*').eq('record_id', recordId)) as ExternalLink[];
}

/** Eine Zeile aus NocoDB - eine je Person, mit ihrem Namen aus dem CRM, wenn der Kontakt sie kennt. */
export interface NocoDBRow {
  name: string;
  data: Record<string, unknown>;
}

/**
 * Die NocoDB-Zeilen einer Organisation (`external_data.rows`, seit CRM 0.7 an ihr), die des
 * gewinnenden Leads zuerst. Der Name kommt vom Kontakt, den der Import aus derselben Zeile anlegte
 * (`external_id` = `Id` der Zeile).
 */
export async function loadOrganizationRows(organizationId: string): Promise<NocoDBRow[]> {
  const [org, contacts] = await Promise.all([
    db.from('crm_organizations').select('id,external_data').eq('id', organizationId).maybeSingle(),
    db.from('crm_contacts').select('external_id,first_name,last_name').eq('organization_id', organizationId)
  ]);
  const data = (unwrap(org) as { external_data?: { rows?: unknown } } | null)?.external_data;
  const rows = Array.isArray(data?.rows) ? (data.rows as Record<string, unknown>[]) : [];
  const names = new Map(
    (unwrap(contacts) as { external_id: string; first_name: string; last_name: string }[]).map((c) => [
      c.external_id,
      [c.first_name, c.last_name].filter(Boolean).join(' ')
    ])
  );
  return rows
    .filter((row) => row && typeof row === 'object')
    .map((row) => ({ name: names.get(String(row.Id ?? '')) ?? '', data: row }));
}
