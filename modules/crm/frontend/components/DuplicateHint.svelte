<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Copy } from '@lucide/svelte';
  import MergeSheet from './MergeSheet.svelte';
  import { loadDuplicates, type DuplicatePair } from '../lib/cleanData';
  import type { TeamMember } from '../types';

  /**
   * Der Hinweis an einer Organisation (CRM 0.8): es gibt mögliche Dubletten - mit „Zusammenführen“.
   * Ohne Treffer erscheint nichts. Gefragt wird beim Öffnen der Organisation und nach dem
   * Zusammenführen - nicht nach jedem Speichern.
   */
  let {
    organizationId,
    team = new Map(),
    onmerged
  }: { organizationId: string; team?: Map<number, TeamMember>; onmerged?: (id: string) => void } = $props();

  let pairs = $state<DuplicatePair[]>([]);
  let merging = $state(false);
  let ids = $state<string[]>([]);

  function refresh(id: string) {
    void loadDuplicates(id).then((found) => (pairs = found)).catch(() => (pairs = []));
  }

  $effect(() => {
    if (organizationId) refresh(organizationId);
  });

  function merged(id: string) {
    if (id === organizationId) refresh(id);
    onmerged?.(id);
  }

  const other = (pair: DuplicatePair) => (pair.a.id === organizationId ? pair.b : pair.a);

  function merge(pair: DuplicatePair) {
    ids = [organizationId, other(pair).id];
    merging = true;
  }
</script>

{#if pairs.length}
  <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-card p-4 sm:p-5" role="status">
    <div class="flex min-w-0 items-start gap-2 text-sm">
      <Copy size={16} class="mt-0.5 shrink-0 text-muted-foreground" />
      <div class="min-w-0">
        <p class="font-medium">{t('crm.duplicates.here', { count: pairs.length })}</p>
        <p class="truncate text-muted-foreground">
          {#each pairs.slice(0, 3) as pair, index (other(pair).id)}{index ? ', ' : ''}<a href="/crm/organisation/{other(pair).id}" class="hover:underline">{other(pair).name}</a>{/each}
        </p>
      </div>
    </div>
    <Button size="sm" variant="outline" onclick={() => merge(pairs[0])}>{t('crm.merge.open')}</Button>
  </div>
  <MergeSheet bind:open={merging} {ids} {team} onmerged={merged} />
{/if}
