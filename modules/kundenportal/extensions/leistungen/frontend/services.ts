/** Leistungen im Portal - Endpunkt (`/api/portal/services`), Typ, Zahlungsart und Stand, Stand eines Projekts. */

import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { BadgeVariant } from '#core/design/ui/badge/index.ts';
import { language, t } from '#core/i18n/i18n.svelte.ts';
import type { ServiceProject } from './groups';

/** Eine Leistung, wie ein Kunde sie sieht (`modules/leistungen/public/`) - ohne Notizen und Belege. */
export interface PortalService {
  id: string;
  title: string;
  product: string | null;
  category: string;
  /** Betrag als Text mit Punkt (`"49.00"`), netto. */
  price_net: string | null;
  billing: 'one_time' | 'monthly' | 'quarterly' | 'yearly' | 'installments';
  installments: number | null;
  start_date: string | null;
  end_date: string | null;
  notice_months: number | null;
  status: 'active' | 'cancelled' | 'ended' | 'planned';
  payment_status: string;
  /** Die Nummern der Rechnungen zur Leistung - zeigen kann sie nur, wer die Rechnungen kennt (`kundenportal.leistung`). */
  invoice_numbers: string[];
  /** Das Projekt der Leistung - nur eines, das unter `projects` steht, sonst `null` (prüft der Server). */
  project_id: string | null;
}

/** Die Leistungen und die freigegebenen Projekte der Organisation - zum Gruppieren (`groups.ts`). */
export async function loadPortalServices(): Promise<{ services: PortalService[]; projects: ServiceProject[] }> {
  const response = await apiFetch('/api/portal/services');
  const data = await readJson<{ services: PortalService[]; projects?: ServiceProject[] }>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return { services: data.services, projects: data.projects ?? [] };
}

export const loadServices = async () => (await loadPortalServices()).services;

/** Alle Rechnungsnummern, die bei einer Leistung stehen - der Rest gehört zu keiner. */
export const assignedInvoices = (services: PortalService[]) => [...new Set(services.flatMap((service) => service.invoice_numbers ?? []))];

/** Der Schlüssel für Preis und Zahlungsart („{amount} monatlich“), mit Raten die Anzahl. */
export const billingKey = (service: PortalService) => `kundenportal.leistungen.billing.${service.billing}`;

const STATUS: Record<string, { key: string; variant: BadgeVariant }> = {
  active: { key: 'kundenportal.leistungen.status.active', variant: 'success' },
  cancelled: { key: 'kundenportal.leistungen.status.cancelled', variant: 'warning' },
  ended: { key: 'kundenportal.leistungen.status.ended', variant: 'secondary' }
};

export const serviceStatus = (status: string) =>
  STATUS[status] ?? { key: 'kundenportal.leistungen.status.active', variant: 'secondary' as BadgeVariant };

export function money(amount: string | null, locale: string): string {
  const value = Number(amount);
  if (amount == null || !Number.isFinite(value)) return '–';
  return new Intl.NumberFormat(locale, { style: 'currency', currency: 'EUR' }).format(value);
}

const date = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale);

/** Die Laufzeit kurz: „bis …“, wenn ein Ende feststeht, sonst „seit …“; ohne Daten leer. */
export function serviceTerm(service: PortalService): string {
  if (service.end_date) return t('kundenportal.leistungen.until', { date: date(service.end_date) });
  if (service.start_date) return t('kundenportal.leistungen.since', { date: date(service.start_date) });
  return '';
}

/**
 * Stand eines Projekts - die Werte aus `modules/projekte` (`Project.STATUSES`), die Texte aus dem
 * Kunden-Portal (`kundenportal.project.status.*`), wie auf der Projektseite.
 */
const PROJECT_STATUS: Record<string, { key: string; variant: BadgeVariant }> = {
  planned: { key: 'kundenportal.project.status.planned', variant: 'secondary' },
  active: { key: 'kundenportal.project.status.active', variant: 'info' },
  paused: { key: 'kundenportal.project.status.paused', variant: 'warning' },
  done: { key: 'kundenportal.project.status.done', variant: 'success' },
  cancelled: { key: 'kundenportal.project.status.cancelled', variant: 'outline' }
};

export const projectStatus = (status: string) => PROJECT_STATUS[status] ?? { key: status, variant: 'outline' as BadgeVariant };
