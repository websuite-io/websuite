<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Stat } from '#core/design/ui/stat/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ExternalLink } from '@lucide/svelte';
  import { loadAnalytics } from '../lib/api';
  import { change, duration } from '../lib/status';
  import type { Analytics, VisitStats } from '../types';
  import MetricCard from './MetricCard.svelte';
  import VisitorChart from './VisitorChart.svelte';

  /**
   * Besucher aus Umami auf der Detailseite: Kennzahlen mit Vergleich zum Zeitraum davor,
   * Verlauf je Tag, Gruppen. Live aus Umami, damit jeder Zeitraum geht; Echtzeit zeigt Umami.
   */
  let { siteId }: { siteId: string } = $props();

  const PERIODS = [7, 30, 90, 365];
  const MAIN = ['pages', 'referrers', 'channels', 'utm_campaign', 'countries', 'devices', 'browsers', 'events'];

  let days = $state(30);
  let data = $state<Analytics | null>(null);
  let failed = $state('');
  let allGroups = $state(false);

  $effect(() => {
    const wanted = days;
    data = null;
    failed = '';
    loadAnalytics(siteId, wanted)
      .then((result) => {
        if (wanted === days) data = result;
      })
      .catch((e) => (failed = (e as Error).message));
  });

  type Tile = { key: string; value: string; delta: number | null; better: 'up' | 'down' };

  function tiles(now: VisitStats, before: VisitStats): Tile[] {
    const rate = (s: VisitStats) => (s.visits ? Math.round((s.bounces / s.visits) * 100) : 0);
    const avg = (s: VisitStats) => (s.visits ? s.totaltime / s.visits : 0);
    return [
      { key: 'visitors', value: String(now.visitors), delta: change(now.visitors, before.visitors), better: 'up' },
      { key: 'visits', value: String(now.visits), delta: change(now.visits, before.visits), better: 'up' },
      { key: 'pageviews', value: String(now.pageviews), delta: change(now.pageviews, before.pageviews), better: 'up' },
      { key: 'bounceRate', value: `${rate(now)} %`, delta: change(rate(now), rate(before)), better: 'down' },
      { key: 'duration', value: duration(avg(now)), delta: change(avg(now), avg(before)), better: 'up' }
    ];
  }

  let groups = $derived(data ? (allGroups ? data.groups : data.groups.filter((g) => MAIN.includes(g))) : []);
</script>

<section class="space-y-4">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h2 class="text-lg font-semibold tracking-tight">{t('webseiten.visitors.title')}</h2>
    <div class="flex items-center gap-2">
      <select
        class="h-9 rounded-md border border-input bg-background px-2 text-sm"
        bind:value={days}
        aria-label={t('webseiten.visitors.period')}
      >
        {#each PERIODS as option (option)}<option value={option}>{t('webseiten.visitors.days', { count: option })}</option>{/each}
      </select>
      {#if data}
        <Hint text={t('webseiten.visitors.openUmami')}>
          <Button variant="ghost" size="icon" href={data.umami_url} target="_blank" rel="noopener noreferrer" aria-label={t('webseiten.visitors.openUmami')}>
            <ExternalLink size={16} />
          </Button>
        </Hint>
      {/if}
    </div>
  </div>

  {#if failed}
    <p class="text-sm text-destructive">{failed}</p>
  {:else if !data}
    <Skeleton class="h-56 w-full" />
  {:else}
    <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <div class="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {#each tiles(data.stats, data.stats.previous) as tile (tile.key)}
          <Stat
            label={t(`webseiten.visitors.${tile.key}`)}
            value={tile.value}
            delta={tile.delta}
            better={tile.better}
            deltaHint={t('webseiten.visitors.comparedHint')}
          />
        {/each}
      </div>
      <VisitorChart series={data.series} />
    </div>

    <div class="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {#each groups as group (group)}
        <MetricCard {siteId} {group} {days} />
      {/each}
    </div>
    <Button variant="ghost" onclick={() => (allGroups = !allGroups)}>
      {allGroups ? t('webseiten.visitors.fewerGroups') : t('webseiten.visitors.allGroups')}
    </Button>
  {/if}
</section>
