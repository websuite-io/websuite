/** Lesen und Schreiben der Leistungen - alles über `/api/db` (gemeinsame Tabellen). */

import { db } from '#core/api/db.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';
import type { Contact, OrganizationChoice, Product, Service, TeamMember } from '../types';

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadTeam(): Promise<Map<number, TeamMember>> {
  const rows = unwrap(await db.from('team_members').select('*').order('username')) as TeamMember[];
  return new Map(rows.map((m) => [m.id, m]));
}

export async function loadServicePage(state: TableState, config: TableConfig): Promise<{ rows: Service[]; total: number }> {
  const result = await applySteps(db.from('leistungen_services').select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Service[], total: result.count ?? result.data.length };
}

export async function loadProductPage(state: TableState, config: TableConfig): Promise<{ rows: Product[]; total: number }> {
  const result = await applySteps(db.from('leistungen_products').select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as Product[], total: result.count ?? result.data.length };
}

export async function loadOrganizationServices(organizationId: string): Promise<Service[]> {
  return unwrap(
    await db.from('leistungen_services').select('*').eq('organization_id', organizationId).order('updated_at', { ascending: false })
  ) as Service[];
}

/** Der Katalog zum Auswählen - alle, das Sheet zeigt nur die aktiven (und das schon gewählte). */
export async function loadProducts(): Promise<Product[]> {
  return unwrap(await db.from('leistungen_products').select('*').order('name')) as Product[];
}

/** Eine Leistung - für ihre Seite (`/leistungen/leistung/<id>`, auch `Table.row_href`). */
export async function loadService(id: string): Promise<Service | null> {
  return unwrap(await db.from('leistungen_services').select('*').eq('id', id).maybeSingle()) as Service | null;
}

/** Ein Produkt - für `?produkt=<id>`. */
export async function loadProduct(id: string): Promise<Product | null> {
  return unwrap(await db.from('leistungen_products').select('*').eq('id', id).maybeSingle()) as Product | null;
}

export async function createService(row: Partial<Service>): Promise<Service> {
  return (unwrap(await db.from('leistungen_services').insert(row).select()) as Service[])[0];
}

export async function updateService(id: string, patch: Partial<Service>): Promise<Service> {
  return (unwrap(await db.from('leistungen_services').update(patch).eq('id', id).select()) as Service[])[0];
}

export async function deleteService(id: string): Promise<void> {
  unwrap(await db.from('leistungen_services').delete().eq('id', id));
}

export async function createProduct(row: Partial<Product>): Promise<Product> {
  return (unwrap(await db.from('leistungen_products').insert(row).select()) as Product[])[0];
}

export async function updateProduct(id: string, patch: Partial<Product>): Promise<Product> {
  return (unwrap(await db.from('leistungen_products').update(patch).eq('id', id).select()) as Product[])[0];
}

/** Die Kontakte einer Organisation aus dem CRM. */
export async function loadContacts(organizationId: string): Promise<Contact[]> {
  return unwrap(await db.from('crm_contacts').select('*').eq('organization_id', organizationId).order('last_name')) as Contact[];
}

/** Organisationen zum Auswählen - gesucht am Server, höchstens acht. */
export async function searchOrganizations(text: string): Promise<OrganizationChoice[]> {
  return unwrap(await db.from('crm_organizations').select('*').search(text).order('name').limit(8)) as OrganizationChoice[];
}

/** Eine Organisation mit Namen - für „Neue Leistung“ an ihrer Seite. */
export async function loadOrganization(id: string): Promise<OrganizationChoice | null> {
  return unwrap(await db.from('crm_organizations').select('*').eq('id', id).maybeSingle()) as OrganizationChoice | null;
}
