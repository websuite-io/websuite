<script lang="ts">
  import { ChartLine, HardDrive, ScrollText, Server, SquareArrowOutUpRight, SquareTerminal } from '@lucide/svelte';
  import { onMount } from 'svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { areaUrl, cockpit, type CockpitArea } from './cockpit.svelte';
  import StatusDot from './StatusDot.svelte';

  /**
   * Terminal (Server 0.1.5): Cockpit auf dem Server - im eigenen Tab, mit eigener Anmeldung. Die
   * WebSuite bettet Cockpit nicht ein (das ginge nur vom selben Ursprung) und kennt keine Zugangsdaten.
   */
  let error = $state('');
  let loaded = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      await cockpit.ensure(true);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loaded = true;
    }
  });

  const info = $derived(cockpit.info);
  const terminal = $derived(info ? areaUrl(info.url, 'terminal') : undefined);
  const links: { area: CockpitArea; icon: typeof Server }[] = [
    { area: 'services', icon: Server },
    { area: 'logs', icon: ScrollText },
    { area: 'storage', icon: HardDrive },
    { area: 'metrics', icon: ChartLine }
  ];
  const PCP = ['pmcd', 'pmlogger', 'pmproxy'] as const;
</script>

<svelte:head><title>{t('libreworkspace.cockpit.page')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="flex items-center gap-1.5 text-2xl font-bold tracking-tight">
      {t('libreworkspace.cockpit.page')}
      <InfoHint text={t('libreworkspace.cockpit.pageHint')} />
    </h1>

    {#if !loaded}
      <Skeleton class="h-40 w-full" />
    {:else if error}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{error}</div>
    {:else if !terminal}
      <div class="space-y-4 rounded-lg border border-dashed bg-card p-4 sm:p-5">
        <p class="flex items-center gap-1.5 text-sm text-muted-foreground">
          {t('libreworkspace.cockpit.notSet')}
          <InfoHint text={t('libreworkspace.cockpit.setupHint')} />
        </p>
        {#if $currentUser?.is_staff}
          <div class="flex gap-2">
            <Button href="/libreworkspace/einstellungen">{t('libreworkspace.cockpit.toSettings')}</Button>
          </div>
        {/if}
      </div>
    {:else}
      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="flex items-center gap-2 text-sm font-medium">
            <SquareTerminal class="size-4" />{t('libreworkspace.cockpit.title')}
          </h2>
          <StatusDot {info} label />
        </div>
        <div class="flex flex-wrap gap-2">
          <Button href={terminal} target="_blank" rel="noopener noreferrer">
            <SquareArrowOutUpRight />{t('libreworkspace.cockpit.open.terminal')}
          </Button>
          {#each links as link (link.area)}
            {@const href = areaUrl(info?.url ?? '', link.area)}
            {#if href}
              <Button variant="outline" {href} target="_blank" rel="noopener noreferrer">
                <link.icon />{t(`libreworkspace.cockpit.short.${link.area}`)}
              </Button>
            {/if}
          {/each}
        </div>
        {#if info?.state?.installed}
          <div class="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border bg-muted/40 p-3 text-xs text-muted-foreground">
            <span class="flex items-center gap-1">{t('libreworkspace.cockpit.pcp')}<InfoHint text={t('libreworkspace.cockpit.pcpHint')} /></span>
            {#each PCP as name (name)}
              {@const on = info.state.pcp[name]}
              <span class="inline-flex items-center gap-1.5">
                <span class="size-2 rounded-full {on ? 'bg-success' : on === false ? 'bg-destructive' : 'bg-muted-foreground/40'}" aria-hidden="true"></span>
                {name}
              </span>
            {/each}
          </div>
        {/if}
      </div>
    {/if}
  </div>
</PageShell>
