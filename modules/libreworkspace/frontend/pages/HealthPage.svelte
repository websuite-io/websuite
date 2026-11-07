<script lang="ts">
  import { RefreshCw } from '@lucide/svelte';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import NotConfigured from '../components/NotConfigured.svelte';
  import AppHealthList from '../components/health/AppHealthList.svelte';
  import CheckSheet from '../components/health/CheckSheet.svelte';
  import OutagesSection from '../components/health/OutagesSection.svelte';
  import ServerCard from '../components/health/ServerCard.svelte';
  import MonitorList from '../components/health/MonitorList.svelte';
  import HistorySection from '../components/health/HistorySection.svelte';
  import DisksSection from '../components/health/DisksSection.svelte';
  import UnitsSection from '../components/health/UnitsSection.svelte';
  import UpdatesSection from '../components/health/UpdatesSection.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { loadInfo } from '../lib/api';
  import {
    loadHealthOverview,
    loadOutages,
    loadSystemData,
    type HealthApp,
    type HealthOverview,
    type OutagesResponse,
    type SystemData
  } from '../lib/healthApi';

  /**
   * Gesundheit des Servers (Server 0.1.3): Werte des Servers, alle Apps mit ihren Teilen, Prüfung je
   * App auf Knopfdruck, Ausfälle mit Verfügbarkeit. Die Übersicht kommt alle 30 Sekunden neu.
   * Seit 0.1.5 dazu für Administratoren die Daten aus dem System: Verlauf (PCP), Platten, Dienste
   * und Timer, Updates - alle 2 Minuten; eine ältere Erweiterung kennt sie nicht (dann fehlen sie).
   * Der Abschnitt „Sicherheit“ ist ein Platz für Erweiterungen (`libreworkspace.health.security`:
   * Weitergabe der Protokolle, Wazuh) - ohne eine davon gibt es ihn nicht.
   */
  let overview = $state<HealthOverview | null>(null);
  let outages = $state<OutagesResponse | null>(null);
  let error = $state('');
  let configured = $state(true);
  let staff = $state(false);
  let loading = $state(false);
  let checking = $state<HealthApp | null>(null);
  let sheetOpen = $state(false);
  let system = $state<SystemData | null>(null);
  let systemError = $state('');
  let systemAt = 0;
  const security = $derived(modules.contributions('libreworkspace.health.security').length > 0);

  async function refreshSystem(force = false) {
    if (!overview?.is_staff || overview.legacy) return;
    if (!force && Date.now() - systemAt < 120_000) return;
    systemAt = Date.now();
    try {
      system = await loadSystemData();
      systemError = '';
    } catch (e) {
      systemError = e instanceof Error ? e.message : String(e);
    }
  }

  async function refresh() {
    loading = true;
    try {
      const [o, list] = await Promise.all([loadHealthOverview(), loadOutages()]);
      overview = o;
      outages = list;
      error = '';
      void refreshSystem();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  function openCheck(app: HealthApp) {
    checking = app;
    sheetOpen = true;
  }

  onMount(() => {
    let timer: ReturnType<typeof setInterval> | undefined;
    void (async () => {
      if (!(await requireUser())) return;
      try {
        const info = await loadInfo();
        configured = info.configured;
        staff = info.is_staff;
      } catch {
        // Die Übersicht sagt selbst, was fehlt.
      }
      await refresh();
      timer = setInterval(refresh, 30_000);
    })();
    return () => clearInterval(timer);
  });
</script>

<svelte:head><title>{t('libreworkspace.gesundheit.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <div class="flex items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{t('libreworkspace.gesundheit.title')}</h1>
      <div class="flex items-center gap-2">
        <Contributions name="libreworkspace.health.cockpit" props={{ area: 'overview' }} />
        {#if overview}
          <span class="hidden text-xs text-muted-foreground sm:inline">
            {t('libreworkspace.gesundheit.checkedAt', { time: new Date(overview.checked_at).toLocaleTimeString() })}
          </span>
        {/if}
        <Hint text={t('libreworkspace.gesundheit.refresh')}>
          <Button variant="ghost" size="icon" onclick={() => { systemAt = 0; void refresh(); }} disabled={loading} aria-label={t('libreworkspace.gesundheit.refresh')}>
            <RefreshCw class={loading ? 'animate-spin' : ''} />
          </Button>
        </Hint>
      </div>
    </div>

    {#if !configured || (error && !overview)}
      <NotConfigured message={error || t('libreworkspace.gesundheit.notConfigured')} {staff} />
    {:else if !overview}
      <div class="space-y-4">
        <Skeleton class="h-40 w-full" />
        <Skeleton class="h-64 w-full" />
      </div>
    {:else}
      <section class="space-y-3">
        <h2 class="text-lg font-semibold tracking-tight">{t('libreworkspace.gesundheit.server')}</h2>
        {#if overview.server}
          <ServerCard server={overview.server} settings={overview.settings} />
        {:else}
          <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">
            {t('libreworkspace.gesundheit.legacy')}
          </div>
        {/if}
      </section>

      {#if overview.is_staff && !overview.legacy && !systemError}
        <HistorySection />
      {/if}

      <section class="space-y-3">
        <h2 class="text-lg font-semibold tracking-tight">{t('libreworkspace.gesundheit.apps')}</h2>
        <AppHealthList apps={overview.apps} system={overview.system} canCheck={overview.is_staff && !overview.legacy} oncheck={openCheck} />
        <MonitorList monitors={overview.monitors ?? []} errors={overview.monitor_errors ?? []} apps={overview.apps} />
      </section>

      {#if system}
        <DisksSection data={system} />
        <UnitsSection data={system.units} />
        <UpdatesSection data={system.updates} />
      {:else if systemError}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{systemError}</div>
      {/if}

      {#if overview.is_staff && security}
        <section class="space-y-3">
          <h2 class="text-lg font-semibold tracking-tight">{t('libreworkspace.gesundheit.security')}</h2>
          <div class="space-y-4">
            <Contributions name="libreworkspace.health.security" />
          </div>
        </section>
      {/if}

      {#if outages}
        <OutagesSection data={outages} staff={overview.is_staff} onsaved={(s) => outages && (outages.settings = s)} />
      {/if}
    {/if}
  </div>
</PageShell>

<CheckSheet app={checking} bind:open={sheetOpen} />
