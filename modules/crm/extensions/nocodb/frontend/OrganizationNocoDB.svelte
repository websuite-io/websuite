<!--
  „Aus NocoDB“ auf der Seite einer Organisation (Platz `crm.organization`): je NocoDB-Zeile (eine je
  Person) ihre Felder, darunter die gespiegelten Datensätze der Organisation. Seit CRM 0.7 liest es
  von der Organisation (`external_data`, `crm_external_links.organization_id`), nicht mehr von ihren
  Leads. Ohne Daten aus NocoDB erscheint nichts.
-->
<script lang="ts">
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import NocoDBDetails from './NocoDBDetails.svelte';
  import { loadExternalLinks, loadOrganizationRows, type ExternalLink, type NocoDBRow } from './data';

  let { organizationId }: { organizationId: string } = $props();

  let rows = $state<NocoDBRow[]>([]);
  let links = $state<ExternalLink[]>([]);

  $effect(() => {
    const id = organizationId;
    loadOrganizationRows(id)
      .then((found) => (rows = found))
      .catch(() => (rows = []));
    loadExternalLinks(id)
      .then((found) => (links = found))
      .catch(() => (links = []));
  });
</script>

{#if rows.length || links.length}
  <section class="space-y-3">
    <h2 class="flex items-center gap-1 text-lg font-semibold tracking-tight">
      {t('crm.nocodb.title')}<InfoHint text={t('crm.nocodb.hint')} />
    </h2>
    {#each rows as row, index (String(row.data.Id ?? index))}
      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        <h3 class="text-sm font-medium">
          {row.name || '–'}
          {#if row.data.KontaktID}
            <span class="text-muted-foreground"> · {t('crm.nocodb.number', { number: String(row.data.KontaktID) })}</span>
          {/if}
        </h3>
        <NocoDBDetails data={row.data} />
      </div>
    {/each}
    {#if links.length}
      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        <NocoDBDetails data={{}} {links} fields={false} />
      </div>
    {/if}
  </section>
{/if}
