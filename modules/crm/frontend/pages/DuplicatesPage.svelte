<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { EyeOff, Merge } from '@lucide/svelte';
  import MergeSheet from '../components/MergeSheet.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import { loadTeam } from '../lib/api';
  import { dismissDuplicate, loadDuplicates, type DuplicatePair, type OrganizationBrief } from '../lib/cleanData';
  import type { TeamMember } from '../types';

  /**
   * Mögliche Dubletten (CRM 0.8): Paare mit Punktzahl und Grund (E-Mail, Name ohne Rechtsform,
   * Telefon, Domain - `backend/duplicates.py`), beste zuerst. Zusammenführen öffnet die Vorschau;
   * „Keine Dublette“ nimmt das Paar aus der Liste.
   */
  let pairs = $state<DuplicatePair[]>([]);
  let loading = $state(true);
  let team = $state<Map<number, TeamMember>>(new Map());
  let merging = $state(false);
  let mergeIds = $state<string[]>([]);

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
    await load();
  });

  async function load() {
    loading = true;
    try {
      pairs = await loadDuplicates();
    } catch (e) {
      toast.error(t('crm.common.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  function startMerge(pair: DuplicatePair) {
    mergeIds = [pair.a.id, pair.b.id];
    merging = true;
  }

  async function dismiss(pair: DuplicatePair) {
    try {
      await dismissDuplicate(pair.a.id, pair.b.id);
      pairs = pairs.filter((p) => p !== pair);
      toast.success(t('crm.duplicates.dismissed'));
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    }
  }

  const reasonText = (pair: DuplicatePair) => pair.reasons.map((r) => t(`crm.duplicates.reason.${r}`)).join(', ');
</script>

{#snippet side(org: OrganizationBrief)}
  <div class="min-w-0 rounded-md border bg-muted/40 p-3">
    <a href="/crm/organisation/{org.id}" class="block truncate font-medium hover:underline">{org.name}</a>
    <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
      <RecordNumber value={org.display_id} />
      {#if org.city}<span>{org.city}</span>{/if}
      <StatusBadge status={org.status} />
    </div>
    {#if org.email || org.website}<div class="mt-1 truncate text-xs text-muted-foreground">{org.email || org.website}</div>{/if}
  </div>
{/snippet}

<PageShell>
  <div class="space-y-8">
    <div class="space-y-1">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('crm.duplicates.title')}<InfoHint text={t('crm.duplicates.hint')} /></h1>
      {#if !loading}<p class="text-sm text-muted-foreground">{t('crm.duplicates.count', { count: pairs.length })}</p>{/if}
    </div>

    {#if loading}
      <div class="space-y-4"><Skeleton class="h-28 w-full" /><Skeleton class="h-28 w-full" /></div>
    {:else if !pairs.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('crm.duplicates.none')}</div>
    {:else}
      <ul class="space-y-4">
        {#each pairs as pair (`${pair.a.id}:${pair.b.id}`)}
          <li class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <p class="text-sm font-medium">
                <span class="tabular-nums">{t('crm.duplicates.score', { score: pair.score })}</span>
                <span class="font-normal text-muted-foreground">· {reasonText(pair)}</span>
              </p>
              <div class="flex gap-2">
                <Hint text={t('crm.duplicates.dismiss')}>
                  <Button size="icon-sm" variant="ghost" onclick={() => dismiss(pair)} aria-label={t('crm.duplicates.dismiss')}><EyeOff /></Button>
                </Hint>
                <Button size="sm" variant="outline" onclick={() => startMerge(pair)}><Merge size={14} class="mr-1" />{t('crm.merge.open')}</Button>
              </div>
            </div>
            <div class="grid gap-2 sm:grid-cols-2">
              {@render side(pair.a)}
              {@render side(pair.b)}
            </div>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</PageShell>

<MergeSheet bind:open={merging} ids={mergeIds} {team} onmerged={() => void load()} />
