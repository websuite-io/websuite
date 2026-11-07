/**
 * Rechnungen im Portal - Endpunkte (`/api/portal/invoices` für Kunden, `/api/kundenportal-rechnungen`
 * für Admins), Typ und Stand einer Rechnung.
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { BadgeVariant } from '#core/design/ui/badge/index.ts';

/** Eine gebuchte Rechnung, wie ein Kunde sie sieht (`modules/erpnext/public/`). */
export interface PortalInvoice {
  number: string;
  posting_date: string | null;
  due_date: string | null;
  /** Beträge als Text mit Punkt (`"119.00"`) - wie Python `Decimal` sie schreibt. */
  grand_total: string;
  outstanding_amount: string;
  currency: string;
  /** Wie ERPNext ihn nennt: Unpaid, Paid, Overdue, Partly Paid, Return … */
  status: string;
}

export async function loadInvoices(): Promise<PortalInvoice[]> {
  const response = await apiFetch('/api/portal/invoices');
  const data = await readJson<{ invoices: PortalInvoice[] }>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data.invoices;
}

/** Wie die Rechnungen im Portal erscheinen - von Admins gestellt, gilt für alle Kunden. */
export interface InvoicePortalSettings {
  /** Eigene Seite „Rechnungen“ mit Eintrag in der Seitenleiste; aus: nur bei den Leistungen. */
  own_page: boolean;
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || parsed === null) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Für Portal-Konten: gibt es die eigene Seite? */
export const loadPortalInvoiceSettings = async () => json<InvoicePortalSettings>(await apiFetch('/api/portal/invoices/settings'));

/** Für Admins (Einstellungen des CRM). */
export const loadInvoiceSettings = async () => json<InvoicePortalSettings>(await apiFetch('/api/kundenportal-rechnungen/settings'));

export const saveInvoiceSettings = async (settings: InvoicePortalSettings) =>
  json<InvoicePortalSettings>(
    await apiFetch('/api/kundenportal-rechnungen/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(settings)
    })
  );

export const pdfUrl = (invoice: PortalInvoice, download = false) =>
  `/api/portal/invoices/${encodeURIComponent(invoice.number)}/pdf${download ? '?download=true' : ''}`;

/** Der Stand aus ERPNext - für Kunden übersetzt; Unbekanntes zeigt sich als „gebucht“. */
const STATUS: Record<string, { key: string; variant: BadgeVariant }> = {
  Paid: { key: 'kundenportal.rechnungen.status.paid', variant: 'success' },
  Unpaid: { key: 'kundenportal.rechnungen.status.unpaid', variant: 'info' },
  Overdue: { key: 'kundenportal.rechnungen.status.overdue', variant: 'destructive' },
  'Partly Paid': { key: 'kundenportal.rechnungen.status.partly', variant: 'warning' },
  Return: { key: 'kundenportal.rechnungen.status.credit', variant: 'secondary' },
  'Credit Note Issued': { key: 'kundenportal.rechnungen.status.credit', variant: 'secondary' }
};

export const invoiceStatus = (status: string) =>
  STATUS[status] ?? { key: 'kundenportal.rechnungen.status.posted', variant: 'secondary' as BadgeVariant };

export function money(amount: string, currency: string, locale: string): string {
  const value = Number(amount);
  if (!Number.isFinite(value)) return amount;
  try {
    return new Intl.NumberFormat(locale, { style: 'currency', currency: currency || 'EUR' }).format(value);
  } catch {
    return `${value.toFixed(2)} ${currency}`;
  }
}
