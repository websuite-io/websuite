import { Table2 } from '@lucide/svelte';
import type { SideGroup } from '#core/shell/sideList.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { loadExternalTables, type ExternalTable } from './data';

/**
 * Die gespiegelten NocoDB-Tabellen in der Seitenleiste des CRM - als `sideGroups` angemeldet, nicht
 * fest im Layout - die Erweiterung `crm.nocodb` bringt ihre Einträge selbst, und das CRM zeigt sie,
 * ohne NocoDB zu kennen.
 *
 * Wie `systemApps`: `groups()` gibt zurück, was da ist, und lädt beim ersten Mal im Hintergrund.
 */
let tables = $state<ExternalTable[] | null>(null);
let pending = false;

export function nocodbGroups(): SideGroup[] {
  if (tables === null && !pending && typeof window !== 'undefined') {
    pending = true;
    void loadExternalTables()
      .then((list) => (tables = list))
      .catch(() => (tables = []))
      .finally(() => (pending = false));
  }
  const shown = (tables ?? []).filter((x) => x.in_sidebar);
  return shown.length
    ? [
        {
          label: t('crm.nav.nocodb'),
          items: shown.map((table) => ({
            id: `nocodb:${table.name}`,
            label: table.label || table.name,
            href: `/crm/nocodb/${encodeURIComponent(table.name)}`,
            icon: Table2,
            count: table.rows
          }))
        }
      ]
    : [];
}

/** Nach dem Abgleich oder Ändern der Einstellungen neu laden. */
export function reloadNocodbGroups(): void {
  tables = null;
}
