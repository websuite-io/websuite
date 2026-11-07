<script lang="ts">
  import { ChevronRight, Box, Cog } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import HealthDot from '../HealthDot.svelte';
  import type { HealthApp, HealthPart } from '../../lib/healthApi';
  import { badParts, formatDuration, partDot, partLabel, secondsSince, sortApps } from '../../lib/serverHealth';

  /**
   * Die Apps des Servers mit ihren Teilen: eine Zeile je App, aufklappbar. Rote zuerst.
   * „Prüfen“ fragt erst auf Knopfdruck die Einzelheiten ab (`CheckSheet`).
   */
  let {
    apps,
    system,
    canCheck,
    oncheck
  }: { apps: HealthApp[]; system: HealthPart[]; canCheck: boolean; oncheck: (app: HealthApp) => void } = $props();

  let open = $state<Record<string, boolean>>({});
  const sorted = $derived(sortApps(apps));

  function healthText(part: HealthPart): string {
    if (part.health === 'healthy') return t('libreworkspace.gesundheit.healthy');
    if (part.health === 'unhealthy') return t('libreworkspace.gesundheit.unhealthy');
    if (part.health === 'starting') return t('libreworkspace.gesundheit.starting');
    return '';
  }
</script>

{#snippet partRow(part: HealthPart)}
  {@const since = secondsSince(part.started_at)}
  <li class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
    <Hint text={`${t(partLabel(part.state))} · ${part.raw_state || part.status}`}>
      <span class="size-2 shrink-0 rounded-full {partDot(part.state)}" role="img" aria-label={t(partLabel(part.state))}></span>
    </Hint>
    {#if part.kind === 'container'}<Box class="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />{:else}<Cog class="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />{/if}
    <span class="min-w-0 flex-1 truncate font-mono text-xs">{part.name}</span>
    <!-- Am Handy unter dem Namen, damit der Name nicht abgeschnitten wird. -->
    <span class="flex w-full flex-wrap items-center gap-x-3 pl-[2.375rem] text-xs text-muted-foreground tabular-nums sm:w-auto sm:pl-0">
      {#if healthText(part)}<span>{healthText(part)}</span>{/if}
      {#if part.restarts}<span>{t('libreworkspace.gesundheit.restarts', { count: part.restarts })}</span>{/if}
      <span>{since == null ? t(partLabel(part.state)) : t('libreworkspace.gesundheit.since', { time: formatDuration(since) })}</span>
    </span>
  </li>
{/snippet}

{#if !apps.length}
  <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">
    {t('libreworkspace.gesundheit.noApps')}
  </div>
{:else}
  <ul class="divide-y rounded-lg border bg-card">
    {#each sorted as app (app.id)}
      {@const bad = badParts(app)}
      <li>
        <div class="flex items-center gap-2 px-3 py-2.5 sm:px-4">
          <button
            type="button"
            class="flex min-w-0 flex-1 items-center gap-3 rounded-md text-left text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            aria-expanded={open[app.id] ?? false}
            onclick={() => (open[app.id] = !open[app.id])}
          >
            <ChevronRight class="size-4 shrink-0 text-muted-foreground transition-transform {open[app.id] ? 'rotate-90' : ''}" aria-hidden="true" />
            <HealthDot state={app.health} />
            <span class="truncate font-medium">{app.name}</span>
            <span class="hidden shrink-0 text-xs text-muted-foreground sm:inline">
              {bad.length
                ? t('libreworkspace.gesundheit.partsBad', { bad: bad.length, count: app.parts.length })
                : t('libreworkspace.gesundheit.parts', { count: app.parts.length })}
            </span>
          </button>
          {#if canCheck}
            <Button variant="outline" size="sm" onclick={() => oncheck(app)}>{t('libreworkspace.gesundheit.check')}</Button>
          {/if}
        </div>
        {#if open[app.id]}
          <ul class="divide-y border-t px-3 pl-10 sm:px-4 sm:pl-12">
            {#each app.parts as part (part.name)}
              {@render partRow(part)}
            {:else}
              <li class="py-2 text-sm text-muted-foreground">{t('libreworkspace.gesundheit.noParts')}</li>
            {/each}
          </ul>
        {/if}
      </li>
    {/each}
  </ul>
{/if}

{#if system.length}
  <div class="space-y-2">
    <h3 class="text-sm font-medium">{t('libreworkspace.gesundheit.system')}</h3>
    <ul class="divide-y rounded-lg border bg-card px-3 sm:px-4">
      {#each system as part (part.name)}
        {@render partRow(part)}
      {/each}
    </ul>
  </div>
{/if}
