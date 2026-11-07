<script lang="ts">
  import type { CustomFieldTable } from '#core/api/customFields.ts';
  import CustomFieldValue from './CustomFieldValue.svelte';

  /**
   * Die Zelle einer Liste zu einer Spalte `x_…` (Core 1.3.4) - mit dem Namen und dem Link eines
   * Verweises aus der Zieltabelle. `tables`: was `loadCustomFieldTables()` liefert.
   */
  interface Props {
    tables: CustomFieldTable[];
    /** Die Tabelle der Liste, etwa `tickets_tickets`. */
    table: string;
    /** Die Spalte, also der Name des Felds. */
    column: string;
    row: object;
  }

  let { tables, table, column, row }: Props = $props();

  let field = $derived(tables.find((entry) => entry.name === table)?.fields.find((f) => f.name === column));
  let target = $derived(field ? tables.find((entry) => entry.name === field.options.target) : undefined);
</script>

{#if field}
  <CustomFieldValue
    {field}
    value={(row as Record<string, unknown>)[column]}
    targetColumns={target?.label_columns ?? []}
    targetHref={target?.row_href}
  />
{/if}
