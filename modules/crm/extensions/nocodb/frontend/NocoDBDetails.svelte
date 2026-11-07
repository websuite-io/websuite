<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ExternalLink } from './data';
  import NocoDBFields from './NocoDBFields.svelte';

  /**
   * Alles, was NocoDB zu einer Person weiss: die Felder ihrer Zeile und die
   * verknüpften Datensätze anderer Tabellen (Sales, Projekte, Tickets …).
   * Nur lesen - geändert wird in NocoDB. Die Feldnamen sind die von NocoDB. `fields={false}`: nur
   * die verknüpften Datensätze (an der Organisation, seit CRM 0.7).
   */
  let {
    data,
    links = [],
    fields = true
  }: { data: Record<string, unknown>; links?: ExternalLink[]; fields?: boolean } = $props();

  /** Zuerst die Nummern, an denen man eine Person wiederfindet. */
  const FIRST = ['KontaktID', 'Organisationsbezeichnung'];

  let groups = $derived.by(() => {
    const byTable = new Map<string, ExternalLink[]>();
    for (const link of links) byTable.set(link.record_table, [...(byTable.get(link.record_table) ?? []), link]);
    return [...byTable.entries()].sort(([a], [b]) => a.localeCompare(b));
  });
</script>


<div class="space-y-4">
  {#if !fields}
    <!-- nur die Verknüpfungen -->
  {:else if Object.keys(data).length}
    <NocoDBFields values={data} order={FIRST} />
    <p class="text-xs text-muted-foreground">
      {t('crm.nocodb.meta', { id: String(data.Id ?? '–'), created: String(data.CreatedAt ?? '–'), updated: String(data.UpdatedAt ?? '–') })}
    </p>
  {:else}
    <p class="text-sm text-muted-foreground">{t('crm.nocodb.none')}</p>
  {/if}

  {#each groups as [table, items] (table)}
    <div class="space-y-2">
      <h3 class="text-sm font-medium">{t('crm.nocodb.linked', { table, count: items.length })}</h3>
      {#each items as item (item.id)}
        <div class="space-y-2 rounded-md border bg-muted/40 p-3">
          <p class="text-sm font-medium">{item.record_title}</p>
          <NocoDBFields values={item.record_data} />
        </div>
      {/each}
    </div>
  {/each}
</div>
