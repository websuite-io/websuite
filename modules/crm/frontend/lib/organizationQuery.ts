import type { FilterDef, TableConfig } from '#core/design/data-table/dataTable.ts';
import type { ListField } from '#core/shell/registry.ts';
import { LEAD_STATUSES, OPEN_STATUSES } from './status';
import { personName } from './chronicle';
import type { TeamMember } from '../types';

/**
 * Die Liste der Organisationen ohne Svelte (CRM 0.7): was sie filtern und sortieren kann, und die
 * gespeicherten Filter „Leads“ und „Kunden“ der Seitenleiste. Hier statt in der Seite, damit es
 * ohne Laufzeit prüfbar ist (`organizationQuery.test.ts`); `organizationTable.ts` reicht `t()`
 * und die Felder anderer Module hinein.
 */

type Translate = (key: string) => string;

export const ORGANIZATION_SORTS = ['updated_at', 'last_contacted_at', 'status', 'name', 'city', 'created_at'];

export function buildOrganizationTableConfig(
  team: Map<number, TeamMember>,
  tr: Translate,
  extra: ListField[] = []
): TableConfig {
  return {
    filters: [
      {
        kind: 'choice',
        key: 'status',
        label: tr('crm.field.status'),
        column: 'status',
        options: LEAD_STATUSES.map((s) => ({ value: s.value, label: tr(s.labelKey) }))
      },
      {
        kind: 'select',
        key: 'an',
        label: tr('crm.field.assignedTo'),
        column: 'assigned_to_id',
        nullValue: 'none',
        options: [
          { value: 'none', label: tr('crm.leads.filter.unassigned') },
          ...[...team.values()].map((m) => ({ value: String(m.id), label: personName(m, tr) }))
        ]
      },
      { kind: 'date', key: 'kontakt', label: tr('crm.leads.lastContacted'), column: 'last_contacted_at' },
      {
        kind: 'empty',
        key: 'angerufen',
        label: tr('crm.leads.filter.called'),
        column: 'last_contacted_at',
        labels: { filled: tr('crm.leads.filter.calledYes'), empty: tr('crm.leads.filter.neverCalled') }
      },
      { kind: 'text', key: 'quelle', label: tr('crm.field.source'), column: 'source' },
      { kind: 'text', key: 'ort', label: tr('crm.field.city'), column: 'city' },
      { kind: 'text', key: 'branche', label: tr('crm.field.industry'), column: 'industry' },
      ...extra
        .filter((field) => field.filter !== 'none')
        .map((field): FilterDef =>
          field.options?.length
            ? {
                kind: 'choice',
                key: field.key,
                label: tr(field.label),
                column: field.column,
                options: field.options.map((option) => ({ value: option.value, label: tr(option.label) }))
              }
            : { kind: 'text', key: field.key, label: tr(field.label), column: field.column }
        )
    ],
    sortable: ORGANIZATION_SORTS,
    defaultSort: { column: 'updated_at', ascending: false },
    pageSize: 50
  };
}

// --- Gespeicherte Filter -----------------------------------------------------------------------

/** `?status=offen` - kurz für alle Phasen, in denen noch telefoniert wird (`OPEN_STATUSES`). */
export const OPEN_ALIAS = 'offen';

export interface SavedView {
  id: 'leads' | 'kunden';
  labelKey: string;
  href: string;
  statuses: readonly string[];
}

export const SAVED_VIEWS: SavedView[] = [
  { id: 'leads', labelKey: 'crm.nav.leads', href: `/crm?status=${OPEN_ALIAS}`, statuses: OPEN_STATUSES },
  { id: 'kunden', labelKey: 'crm.nav.customers', href: '/crm?status=kunde', statuses: ['kunde'] }
];

/**
 * Die Adresse mit `status=offen` ausgeschrieben (`status=lead&status=quali_call …`) - so liest sie
 * die Datentabelle. `null`, wenn es nichts auszuschreiben gibt.
 */
export function expandStatusAlias(params: Pick<URLSearchParams, 'getAll' | 'entries'> & Iterable<[string, string]>): string | null {
  const statuses = params.getAll('status');
  if (!statuses.includes(OPEN_ALIAS)) return null;
  const next = new URLSearchParams();
  for (const [key, value] of params) if (key !== 'status') next.append(key, value);
  const wanted = new Set(statuses.filter((s) => s !== OPEN_ALIAS));
  for (const s of OPEN_STATUSES) wanted.add(s);
  for (const s of wanted) next.append('status', s);
  return next.toString();
}

/** Welcher gespeicherte Filter gerade gilt - der Status muss genau passen, weitere Filter dürfen dazukommen. */
export function savedViewOf(params: Pick<URLSearchParams, 'getAll'>): SavedView['id'] | null {
  const statuses = params.getAll('status');
  const set = new Set(statuses.includes(OPEN_ALIAS) ? [...statuses.filter((s) => s !== OPEN_ALIAS), ...OPEN_STATUSES] : statuses);
  for (const view of SAVED_VIEWS) {
    if (set.size === view.statuses.length && view.statuses.every((s) => set.has(s))) return view.id;
  }
  return null;
}
