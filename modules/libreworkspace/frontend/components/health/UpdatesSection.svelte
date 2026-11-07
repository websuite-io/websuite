<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { SystemData } from '../../lib/healthApi';

  /** Ausstehende Updates (Server 0.1.5), Sicherheitsupdates zuerst - nur lesend. */
  let { data }: { data: SystemData['updates'] } = $props();
  let all = $state(false);
  const shown = $derived(all ? data.packages : data.packages.slice(0, 8));
</script>

<section class="space-y-3">
  <h2 class="flex items-center gap-1.5 text-lg font-semibold tracking-tight">
    {t('libreworkspace.gesundheit.updatesTitle')}
    <InfoHint text={t('libreworkspace.gesundheit.updatesHint')} />
  </h2>
  {#if !data.available}
    <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('libreworkspace.gesundheit.updatesUnavailable')}</div>
  {:else if !data.count}
    <div class="flex items-center gap-2 rounded-lg border bg-card p-4 text-sm sm:p-5">
      <span class="size-2 shrink-0 rounded-full bg-success" aria-hidden="true"></span>{t('libreworkspace.gesundheit.updatesNone')}
    </div>
  {:else}
    <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <div class="flex flex-wrap items-center gap-2 text-sm">
        <span class="font-medium">{t('libreworkspace.gesundheit.updates', { count: data.count })}</span>
        {#if data.security}<Badge variant="destructive">{t('libreworkspace.gesundheit.updatesSecurity', { count: data.security })}</Badge>{/if}
      </div>
      <ul class="divide-y rounded-md border text-sm">
        {#each shown as pkg (pkg.name)}
          <li class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-3 py-2">
            <span class="flex min-w-0 items-center gap-2">
              <span class="truncate font-medium">{pkg.name}</span>
              {#if pkg.security}<Badge variant="outline" class="text-destructive">{t('libreworkspace.gesundheit.securityShort')}</Badge>{/if}
            </span>
            <span class="truncate text-xs text-muted-foreground tabular-nums">{pkg.from} → {pkg.version}</span>
          </li>
        {/each}
      </ul>
      {#if data.packages.length > 8}
        <div class="flex justify-end gap-2">
          <Button variant="ghost" size="sm" onclick={() => (all = !all)}>
            {all ? t('libreworkspace.gesundheit.showLess') : t('libreworkspace.gesundheit.showAll', { count: data.packages.length })}
          </Button>
        </div>
      {/if}
    </div>
  {/if}
</section>
