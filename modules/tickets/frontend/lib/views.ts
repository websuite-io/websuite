/**
 * Die festen Ansichten der Liste (Ticket 0.6): „Mir zugeteilt“, „Meine Gruppe“, „Nicht zugeteilt“ -
 * Adressen mit den Filtern der Liste (`zugeteilt`, `warteschlange`, `status`), nur was zu tun ist.
 */

import { appPath } from '#core/design/safeHref.ts';
import type { FilterDef } from '#core/design/data-table/dataTable.ts';

export type View = 'mine' | 'group' | 'unassigned';

const OPEN = ['open', 'in_progress', 'waiting'];

export function viewHref(view: View, userId: string | number, queues: string[]): string {
  const params = new URLSearchParams();
  for (const status of OPEN) params.append('status', status);
  if (view === 'mine') params.set('zugeteilt', String(userId));
  if (view === 'unassigned') params.set('zugeteilt', 'niemand');
  if (view === 'group') for (const queue of queues) params.append('warteschlange', queue);
  return `/tickets?${params.toString()}`;
}

/** Welche Ansicht eine Adresse zeigt - `null` für alle anderen. */
export function viewOf(params: Pick<URLSearchParams, 'get' | 'getAll' | 'keys'>, userId: string): View | null {
  const statuses = params.getAll('status');
  if (statuses.length !== OPEN.length || !OPEN.every((s) => statuses.includes(s))) return null;
  const assigned = params.get('zugeteilt');
  const queues = params.getAll('warteschlange');
  const others = [...params.keys()].filter((k) => !['status', 'zugeteilt', 'warteschlange'].includes(k));
  if (others.length) return null;
  if (assigned === 'niemand' && !queues.length) return 'unassigned';
  if (assigned && assigned === userId && !queues.length) return 'mine';
  if (!assigned && queues.length) return 'group';
  return null;
}

/** Schlüssel des Filters „Organisation“ in der Adresse der Liste (`/tickets?organisation=…`). */
export const ORGANIZATION_PARAM = 'organisation';

/**
 * Die Liste der Tickets, gefiltert auf eine Organisation - der Weg von der Karte im CRM zu allen
 * Tickets, wenn sie nur die neuesten zeigt. Die Kennung kommt aus Daten, darum kodiert und über
 * `appPath` (bleibt ein Pfad dieser App); ohne Kennung die ganze Liste.
 */
export function organizationHref(organizationId: string): string {
  const id = organizationId.trim();
  if (!id) return '/tickets';
  const params = new URLSearchParams({ [ORGANIZATION_PARAM]: id });
  return appPath(`/tickets?${params.toString()}`) ?? '/tickets';
}

/**
 * Der Filter „Organisation“ der Liste: als Chip über der Liste, nicht im Menü - man kommt über den
 * Link der Karte im CRM hierher. `organization` (sobald geladen) gibt dem Chip den Namen. Gefiltert
 * wird am Server über `/api/db` mit `organization_id` - mit denselben Rechten wie ohne Filter.
 */
export function organizationFilter(label: string, organization: { id: string; name: string } | null): FilterDef {
  return {
    kind: 'select',
    key: ORGANIZATION_PARAM,
    label,
    column: 'organization_id',
    chip: true,
    options: organization ? [{ value: organization.id, label: organization.name }] : []
  };
}
