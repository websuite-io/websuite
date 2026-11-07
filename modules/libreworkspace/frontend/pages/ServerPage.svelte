<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import HealthDot from '../components/HealthDot.svelte';
  import NotConfigured from '../components/NotConfigured.svelte';
  import AppIcon from '../components/AppIcon.svelte';
  import { loadApps, loadHealth, loadInfo, loadStatus, type AppHealth, type AppsResponse, type SystemStatus } from '../lib/api';
  import { countHealth } from '../lib/health';
  import { openApp } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

  /**
   * Die App „Server“: Zustand des Servers und die Apps von Libre Workspace.
   * Übernommen aus App-Center und Statusleiste des WebSuite-Frontends - in 0.1
   * nur zum Lesen; Installieren und Aktionen folgen.
   */

  let staff = $state(false);
  let error = $state('');
  let status = $state<SystemStatus | null>(null);
  let apps = $state<AppsResponse | null>(null);
  let health = $state<Record<string, AppHealth>>({});
  let catalogLoading = $state(false);

  const installed = $derived(apps?.apps.filter((a) => a.installed) ?? []);
  const available = $derived(apps?.apps.filter((a) => !a.installed) ?? []);
  const counts = $derived(countHealth(health));

  async function refresh() {
    try {
      const [s, a, h] = await Promise.all([loadStatus(), loadApps(apps?.catalog_loaded ?? false), loadHealth()]);
      status = s;
      apps = a;
      health = h.apps;
      error = '';
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  async function loadCatalog() {
    catalogLoading = true;
    try {
      apps = await loadApps(true);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      catalogLoading = false;
    }
  }

  onMount(() => {
    let timer: ReturnType<typeof setInterval> | undefined;
    void (async () => {
      if (!(await requireUser())) return;
      try {
        staff = (await loadInfo()).is_staff;
      } catch {
        staff = false;
      }
      await refresh();
      timer = setInterval(refresh, 15_000);
    })();
    return () => clearInterval(timer);
  });

  const tone = (v: number | null | undefined) =>
    v == null ? '' : v >= 90 ? '[&>*]:bg-destructive' : v >= 75 ? '[&>*]:bg-warning' : '';
</script>

<svelte:head><title>Server - {BRAND.name}</title></svelte:head>

<PageShell>
  <div class="space-y-6">
    <h1 class="text-2xl font-bold tracking-tight">{t('libreworkspace.nav.apps')}</h1>

    {#if error && !apps}
      <NotConfigured message={error} {staff} />
    {:else if !apps}
      <p class="text-sm text-muted-foreground">{t('libreworkspace.ui.laedt')}</p>
    {:else}
      {#if status}
        <section aria-label={t('libreworkspace.ui.auslastung')} class="grid gap-3 sm:grid-cols-3">
          {#each [
            { label: 'CPU', value: status.cpu_percent, detail: '' },
            { label: t('libreworkspace.hardware.ram'), value: status.ram?.percent, detail: status.ram ? t('libreworkspace.server.usedOf', { used: status.ram.used_gib.toFixed(1), total: status.ram.total_gib.toFixed(1) }) : '' },
            { label: t('libreworkspace.server.storage'), value: status.primary_disk?.used_percent, detail: status.primary_disk ? t('libreworkspace.server.usedOf', { used: status.primary_disk.used_gib.toFixed(0), total: status.primary_disk.total_gib.toFixed(0) }) : '' }
          ] as row (row.label)}
            <div class="rounded-lg border bg-card p-3">
              <div class="flex items-baseline justify-between gap-2 text-sm">
                <span class="font-medium">{row.label}</span>
                <span class="tabular-nums text-muted-foreground">{row.value == null ? '–' : `${Math.round(row.value)} %`}</span>
              </div>
              <Progress value={row.value ?? 0} class="mt-2 h-1.5 {tone(row.value)}" />
              {#if row.detail}<p class="mt-1.5 text-xs text-muted-foreground">{row.detail}</p>{/if}
            </div>
          {/each}
        </section>
      {/if}

      <section aria-labelledby="installiert" class="space-y-2">
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="installiert" class="text-lg font-semibold">{t('libreworkspace.server.installedCount', { count: installed.length })}</h2>
          <p class="text-xs text-muted-foreground">
            {counts.failed + counts.degraded + counts.stopped
              ? t('libreworkspace.server.runningWithProblems', {
                  count: counts.running,
                  problems: counts.failed + counts.degraded + counts.stopped
                })
              : t('libreworkspace.server.running', { count: counts.running })}
          </p>
        </div>
        {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
        <ul class="divide-y rounded-lg border bg-card">
          {#each installed as app (app.id)}
            {@const state = health[app.id]?.health}
            <li class="flex items-center gap-3 p-3">
              <AppIcon appId={app.id} />
              <div class="min-w-0 flex-1">
                {#if staff}
                  <button type="button" class="truncate font-medium hover:underline" onclick={() => openApp(app)}>{app.name}</button>
                {:else}
                  <p class="truncate font-medium">{app.name}</p>
                {/if}
                <p class="truncate text-xs text-muted-foreground">{app.description}</p>
              </div>
              {#if app.busy}<span class="text-xs text-muted-foreground">{t('libreworkspace.ui.aufgabeLaeuft')}</span>{/if}
              {#if app.last_task && !app.last_task.success}<span class="text-xs text-destructive">{t('libreworkspace.ui.letzteAufgabeFehlgeschlagen')}</span>{/if}
              <HealthDot {state} label />
            </li>
          {:else}
            <li class="p-3 text-sm text-muted-foreground">{t('libreworkspace.ui.keineAppsInstalliert')}</li>
          {/each}
        </ul>
      </section>

      <section aria-labelledby="katalog" class="space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 id="katalog" class="text-lg font-semibold">{t('libreworkspace.server.catalog')}</h2>
          {#if !apps.catalog_loaded}
            <Button variant="outline" size="sm" onclick={loadCatalog} disabled={catalogLoading}>
              {catalogLoading ? t('libreworkspace.server.catalogLoading') : t('libreworkspace.server.loadCatalog')}

            </Button>
          {/if}
        </div>
        {#if apps.catalog_error}<p class="text-sm text-destructive">{apps.catalog_error}</p>{/if}
        {#if apps.catalog_loaded || available.length}
          <ul class="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {#each available as app (app.id)}
              <li class="flex items-start gap-3 rounded-lg border bg-card p-3">
                <AppIcon appId={app.id} />
                <div class="min-w-0">
                  <p class="truncate font-medium">{app.name}</p>
                  <p class="line-clamp-2 text-xs text-muted-foreground">{app.description}</p>
                </div>
              </li>
            {:else}
              <li class="text-sm text-muted-foreground">{t('libreworkspace.ui.alleVerfuegbarenAppsSindInstalliert')}</li>
            {/each}
          </ul>
          {#if staff}
            <p class="text-xs text-muted-foreground">
              <a href="/libreworkspace/verwaltung?bereich=apps/store" class="underline hover:text-foreground">{t('libreworkspace.ui.appsInstallierenImAppCenter')}</a>
            </p>
          {/if}
        {/if}
      </section>
    {/if}
  </div>
</PageShell>
