/**
 * Rechte eines Portal-Zugangs in der Oberfläche (Kunden-Portal 0.5): Vorgaben, Zusammenfassung in
 * einer Zeile, und was ein Verwalter ohne Admin vergeben kann. Die Regeln selbst stehen am Server
 * (`backend/access.py`, `covers`) - hier nur, damit die Oberfläche nichts anbietet, was er ablehnt.
 */
import type { InvoiceLevel, PortalProjectChoice, PortalRights } from '../types';

export const INVOICE_LEVELS: InvoiceLevel[] = ['none', 'projects', 'all'];

/** Vorgabe für einen neuen Zugang neben dem Admin: alle Projekte, keine Rechnungen, schreibend. */
export const defaultRights = (): PortalRights => ({
  admin: false,
  projects: 'all',
  invoices: 'none',
  read_only: false,
  manage_accounts: false
});

/** Was ein Verwalter höchstens vergeben kann - ein Admin alles. */
export function grantable(manager: PortalRights) {
  return {
    admin: manager.admin,
    allProjects: manager.admin || manager.projects === 'all',
    projects: (id: string) => manager.admin || manager.projects === 'all' || manager.projects.includes(id),
    invoices: (level: InvoiceLevel) => manager.admin || INVOICE_LEVELS.indexOf(level) <= INVOICE_LEVELS.indexOf(manager.invoices),
    write: manager.admin || !manager.read_only,
    manage: manager.admin || manager.manage_accounts
  };
}

/** Deckt `manager` alles ab, was `target` darf? Sonst verwaltet er den Zugang nicht. */
export function covers(manager: PortalRights, target: PortalRights): boolean {
  if (manager.admin) return true;
  if (target.admin) return false;
  const can = grantable(manager);
  const projects = target.projects === 'all' ? can.allProjects : target.projects.every((id) => can.projects(id));
  return projects && can.invoices(target.invoices) && (target.read_only || can.write) && (!target.manage_accounts || can.manage);
}

export interface RightsLabels {
  admin: string;
  allProjects: string;
  projects: (count: number, names: string) => string;
  invoices: Record<InvoiceLevel, string>;
  readOnly: string;
  manage: string;
}

/** Die Rechte in einer Zeile: „IT-Projekt · Rechnungen ihrer Projekte · nur lesen“. */
export function summary(rights: PortalRights, projects: PortalProjectChoice[], labels: RightsLabels): string {
  if (rights.admin) return labels.admin;
  const ids = rights.projects;
  const names = ids === 'all' ? '' : projects.filter((p) => ids.includes(p.id)).map((p) => p.name).join(', ');
  const parts = [ids === 'all' ? labels.allProjects : labels.projects(ids.length, names), labels.invoices[rights.invoices]];
  if (rights.read_only) parts.push(labels.readOnly);
  if (rights.manage_accounts) parts.push(labels.manage);
  return parts.join(' · ');
}

/** Eine Vorgabe, die ein Verwalter auch vergeben kann - sonst lehnte der Server das Anlegen ab. */
export function capped(rights: PortalRights, manager: PortalRights | null): PortalRights {
  if (!manager || manager.admin) return rights;
  const can = grantable(manager);
  return {
    ...rights,
    admin: false,
    projects: rights.projects === 'all' && !can.allProjects ? [...(manager.projects as string[])] : rights.projects,
    invoices: can.invoices(rights.invoices) ? rights.invoices : manager.invoices,
    read_only: rights.read_only || !can.write,
    manage_accounts: rights.manage_accounts && can.manage
  };
}
