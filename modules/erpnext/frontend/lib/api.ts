/** Die Endpunkte des Moduls - `/api/erpnext` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface ErpInvoice {
  name: string;
  /** Das Unternehmen der WebSuite, dem ihre Company in ERPNext gehört (Core 1.3.5, Stufe 5). */
  company_id: string;
  posting_date: string | null;
  due_date: string | null;
  grand_total: string;
  outstanding_amount: string;
  currency: string;
  /** Wie ERPNext ihn nennt: Draft, Unpaid, Paid, Overdue, Partly Paid, Cancelled, Return … */
  status: string;
  docstatus: number;
  organization_id?: string;
  organization_name?: string;
}

export interface ErpOrganization {
  configured: boolean;
  customer: { name: string; title: string } | null;
  invoices: ErpInvoice[];
  error: string;
}

export interface ErpSettings {
  connection_id: string;
  last_sync_at: string | null;
  last_error: string;
  linked: number;
  /** Gibt es eine Verbindung - die gewählte oder, ohne Wahl, die des Moduls Frappe? */
  configured: boolean;
}

/** Eine Company in ERPNext. */
export interface ErpCompanyOption {
  name: string;
  abbr: string;
  currency: string;
  chart: string;
}

/** Unternehmen der WebSuite ↔ Company in ERPNext (`/api/erpnext/companies`, nur Admins). */
export interface ErpCompanies {
  configured: boolean;
  companies: { id: string; name: string; short: string; color: string; active: boolean; erp_company: string }[];
  /** Noch nichts zugeordnet: alle Rechnungen gehören dem ersten Unternehmen (wie vor Stufe 5). */
  fallback: boolean;
  erp_companies: ErpCompanyOption[];
  error: string;
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/erpnext${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadOrganization = (id: string, refresh = false) =>
  call<ErpOrganization>(`/organizations/${id}${refresh ? '?refresh=true' : ''}`);
export const setCustomer = (id: string, body: { customer?: string | null; title?: string; create?: boolean }) =>
  call<ErpOrganization>(`/organizations/${id}/customer`, 'PUT', body);
export const loadCustomers = (organizationId: string) =>
  call<{ customers: { name: string; title: string }[]; suggested: string }>(
    `/customers?organization_id=${encodeURIComponent(organizationId)}`
  );
export const loadOpenItems = () => call<{ invoices: ErpInvoice[] }>('/open');
export const loadErpSettings = () => call<ErpSettings>('/settings');
export const saveErpSettings = (values: Partial<ErpSettings>) => call<ErpSettings>('/settings', 'PUT', values);
export const loadErpCompanies = () => call<ErpCompanies>('/companies');
export const saveErpCompany = (companyId: string, body: { erp_company: string } | { create: { name: string; abbr: string } }) =>
  call<ErpCompanies>(`/companies/${encodeURIComponent(companyId)}`, 'PUT', body);
export const pdfUrl = (name: string) => `/api/erpnext/invoices/${encodeURIComponent(name)}/pdf`;

/** Betrag in der Sprache der Oberfläche. */
export function money(amount: string, currency: string, locale: string): string {
  return new Intl.NumberFormat(locale, { style: 'currency', currency: currency || 'EUR' }).format(Number(amount));
}

/** Farbe des Stands - nur Badge-Varianten. */
export function statusVariant(status: string): 'success' | 'warning' | 'destructive' | 'secondary' | 'outline' {
  if (status === 'Paid') return 'success';
  if (status === 'Overdue') return 'destructive';
  if (status === 'Unpaid' || status === 'Partly Paid') return 'warning';
  if (status === 'Draft') return 'secondary';
  return 'outline';
}

export const statusKey = (status: string) =>
  ({ Paid: 'paid', Overdue: 'overdue', Unpaid: 'unpaid', 'Partly Paid': 'partlyPaid', Draft: 'draft', Cancelled: 'cancelled', Return: 'return' })[
    status
  ] ?? 'other';
