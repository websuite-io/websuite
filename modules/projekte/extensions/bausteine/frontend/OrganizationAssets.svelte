<script lang="ts">
  import { page } from '$app/state';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadOrganization, type OrganizationType } from './api.svelte';
  import { STATES, assetHref } from './logic';
  import StateDot from './StateDot.svelte';

  /**
   * Die Bausteine einer Organisation - ein Beitrag zur Seite der Organisation im CRM (Platz `crm.organization`):
   * je Bausteinart der Stand (fehlt, Entwurf, fertig, zu prüfen) und die Projekte mit Meilensteinen dazu.
   * Ein Klick öffnet den Baustein auf seiner Seite zum Ausfüllen; „Zurück“ führt hierher. Ohne Bausteinarten
   * erscheint nichts. Je Baustein ein Platz für weitere Stände (`projekte.bausteine.asset.state`, Props `assetId`,
   * `class`) - etwa der im Kunden-Portal (`kundenportal.bausteine`).
   */
  let { organizationId }: { organizationId: string; organizationName?: string } = $props();

  let rows = $state<OrganizationType[]>([]);

  $effect(() => {
    void refresh(organizationId);
  });

  async function refresh(id: string) {
    rows = await loadOrganization(id).catch(() => []);
  }

  let ready = $derived(rows.filter((r) => r.state === 'ready').length);
  const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(language.locale) : '');
</script>

{#if rows.length}
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h2 class="flex items-center gap-1 text-sm font-medium">
      {t('projekte.bausteine.org.title', { ready, total: rows.length })}<InfoHint text={t('projekte.bausteine.org.hint')} />
    </h2>
    <ul class="divide-y text-sm">
      {#each rows as row (row.asset_type.id)}
        <li class="flex items-start gap-2 py-2">
          <span class="pt-1.5"><StateDot state={row.state} /></span>
          <div class="min-w-0 flex-1">
            <a
              href={assetHref({ assetId: row.asset?.id, typeId: row.asset_type.id, organizationId, from: page.url.pathname })}
              class="block max-w-full truncate font-medium hover:underline"
            >{row.asset_type.name}</a>
            {#if row.projects.length}
              <p class="truncate text-xs text-muted-foreground">
                {#each row.projects as used, i (used.project_id + used.milestone_title)}{#if i}{', '}{/if}<a href="/projekte/projekt/{used.project_id}" class="hover:underline">{used.project_name}</a>{/each}
              </p>
            {/if}
          </div>
          {#if row.asset}
            <Contributions name="projekte.bausteine.asset.state" props={{ assetId: row.asset.id, class: 'mt-1.5' }} />
          {/if}
          <span class="shrink-0 pt-0.5 text-xs text-muted-foreground">
            {#if row.asset?.version}{t('projekte.bausteine.version', { version: row.asset.version })}{' · '}{day(row.asset.done_at)}{:else}{t(STATES[row.state].labelKey)}{/if}
          </span>
        </li>
      {/each}
    </ul>
  </section>
{/if}
