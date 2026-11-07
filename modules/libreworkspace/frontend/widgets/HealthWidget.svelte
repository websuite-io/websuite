<!-- Zustand der Apps von Libre Workspace - rote Apps und Teile mit Namen, alle 30 Sekunden neu. -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import HealthDot from '../components/HealthDot.svelte';
  import { loadApps, loadHealth, type AppHealthState } from '../lib/api';
  import { loadHealthOverview } from '../lib/healthApi';
  import { healthLook } from '../lib/health';
  import { sortApps } from '../lib/serverHealth';

  /**
   * Seit Server 0.1.3 aus der Übersicht der Seite „Gesundheit“ (mit Teilen); eine ältere
   * Erweiterung kennt sie nicht - dann wie bisher nur der Zustand je App.
   */
  let { report, size }: WidgetProps = $props();
  type Row = { id: string; name: string; health: AppHealthState; bad: string[] };
  let rows = $state<Row[] | null>(null);
  let error = $state('');

  const running = $derived(rows ? rows.filter((r) => r.health === 'running').length : 0);
  const problems = $derived(rows ? sortApps(rows.filter((r) => healthLook(r.health).alarming)) : []);

  async function fromOverview(): Promise<Row[]> {
    const overview = await loadHealthOverview();
    return overview.apps.map((a) => ({
      id: a.id,
      name: a.name,
      health: a.health,
      bad: a.parts.filter((p) => p.state !== 'up').map((p) => p.name)
    }));
  }

  async function fromLegacy(): Promise<Row[]> {
    const [health, apps] = await Promise.all([loadHealth(), loadApps().catch(() => null)]);
    const names = Object.fromEntries((apps?.apps ?? []).map((x) => [x.id, x.name]));
    return Object.entries(health.apps).map(([id, a]) => ({ id, name: names[id] ?? id, health: a.health, bad: [] }));
  }

  async function refresh() {
    try {
      rows = await fromOverview().catch(fromLegacy);
      error = '';
      report(
        problems.length
          ? { tone: 'warning', label: t('libreworkspace.ws.health.problems', { count: problems.length }) }
          : { tone: 'ok', label: t('libreworkspace.ws.health.allRunning') }
      );
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('libreworkspace.ws.health.unreachable') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 30_000);
    return () => clearInterval(timer);
  });
</script>

{#if error}
  <p class="text-sm text-muted-foreground">{error}</p>
{:else if !rows}
  <p class="text-sm text-muted-foreground">{t('libreworkspace.ui.laedt2')}</p>
{:else}
  <a href="/libreworkspace/gesundheit" class="flex h-full flex-col gap-2 rounded-md text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
    <p><span class="text-3xl font-semibold tabular-nums">{running}</span> <span class="text-muted-foreground">{t('libreworkspace.ui.inBetrieb')}</span></p>
    {#if problems.length && size.h >= 2}
      <ul class="space-y-1.5">
        {#each problems.slice(0, 4) as app (app.id)}
          <li class="min-w-0">
            <div class="flex items-center justify-between gap-2">
              <span class="truncate font-medium">{app.name}</span>
              <HealthDot state={app.health} label />
            </div>
            {#if app.bad.length}
              <p class="truncate font-mono text-xs text-muted-foreground">{app.bad.join(', ')}</p>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
  </a>
{/if}
