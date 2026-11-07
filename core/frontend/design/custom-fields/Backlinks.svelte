<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { backlinkTitle, backlinksHidden, loadBacklinks, rowHref, type BacklinkGroup } from '#core/api/customFields.ts';

  /**
   * „Verweise hierher“ (Core 1.3.4) - welche Datensätze über ein Verweis-Zusatzfeld auf diese Zeile
   * zeigen, gruppiert nach Tabelle und Feld (`GET /api/custom-fields/backlinks`). Der Server liefert
   * nur, was das Konto lesen darf, je Feld begrenzt. Zeigt nichts hierher, erscheint nichts.
   *
   *   <Backlinks table="crm_organizations" id={organization.id} />
   */
  let { table, id }: { table: string; id: string } = $props();

  let groups = $state<BacklinkGroup[]>([]);

  $effect(() => {
    const name = table;
    const rowId = id;
    groups = [];
    if (!name || !rowId) return;
    loadBacklinks(name, rowId)
      .then((found) => {
        if (name === table && rowId === id) groups = found;
      })
      .catch(() => (groups = []));
  });
</script>

{#if groups.length}
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5" data-backlinks>
    <h3 class="inline-flex items-center gap-1.5 text-sm font-medium">{t('customFields.backlinks.title')}<InfoHint text={t('customFields.backlinks.hint')} /></h3>
    {#each groups as group (`${group.table}:${group.field.name}`)}
      <div class="space-y-1.5">
        <p class="text-xs text-muted-foreground">{backlinkTitle(group, language.locale, t)} · {group.total}</p>
        <ul class="divide-y text-sm">
          {#each group.rows as row (row.id)}
            {@const href = rowHref(group.row_href, row.id)}
            <li class="flex items-center justify-between gap-2 py-1.5">
              {#if href}
                <a {href} class="min-w-0 truncate font-medium hover:underline">{row.label}</a>
              {:else}
                <span class="min-w-0 truncate font-medium">{row.label}</span>
              {/if}
              {#if row.display_id && row.display_id !== row.label}
                <RecordNumber value={row.display_id} class="shrink-0 text-xs" />
              {/if}
            </li>
          {/each}
        </ul>
        {#if backlinksHidden(group)}
          <p class="text-xs text-muted-foreground">{t('customFields.backlinks.more', { count: backlinksHidden(group) })}</p>
        {/if}
      </div>
    {/each}
  </section>
{/if}
