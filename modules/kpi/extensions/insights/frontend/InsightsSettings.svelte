<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Copy, ExternalLink, Eye, KeyRound } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadSettings, releaseCharts, renewSecret, showSecret, type InsightsSettings } from './api';
  import { reloadCatalog } from './catalog.svelte';

  /**
   * Frappe Insights in den Einstellungen von KPI (Platz `kpi.settings`): welche Diagramme das Team
   * sieht (nur, was in Insights für alle frei ist, und nur, was hier eingeschaltet ist), und die
   * Warnungen aus Insights (Kanal Webhook) - Adresse und Geheimnis zum Eintragen drüben.
   */
  let settings = $state<InsightsSettings | null>(null);
  let busy = $state(false);

  onMount(async () => {
    try {
      settings = await loadSettings();
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');
  const home = $derived(safeWebUrl(settings?.insights_url));

  async function run(action: () => Promise<InsightsSettings>, done?: string) {
    busy = true;
    try {
      const secret = settings?.secret ?? '';
      const next = await action();
      settings = { ...next, secret: next.secret || secret };
      if (done) toast.success(t(done));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  async function toggle(name: string, on: boolean) {
    const released = (settings?.charts ?? []).filter((c) => (c.name === name ? on : c.released)).map((c) => c.name);
    await run(() => releaseCharts(released), on ? 'kpi.insights.settings.released' : 'kpi.insights.settings.withdrawn');
    reloadCatalog();
  }

  async function renew() {
    const ok = await confirmAction({
      title: t('kpi.insights.settings.renew.title'),
      description: t('kpi.insights.settings.renew.description'),
      confirmLabel: t('kpi.insights.settings.renew')
    });
    if (ok) await run(renewSecret, 'kpi.insights.settings.renewed');
  }

  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      toast.success(t('kpi.insights.settings.copied'));
    } catch {
      toast.error(t('kpi.insights.settings.copyFailed'));
    }
  }

  const alertState = $derived.by(() => {
    if (!settings) return { text: '', dot: '' };
    if (settings.last_error) return { text: t('kpi.insights.settings.alertError', { error: settings.last_error }), dot: 'bg-destructive' };
    if (settings.last_alert_at)
      return {
        text: t('kpi.insights.settings.lastAlert', { title: settings.last_alert_title, when: when(settings.last_alert_at) }),
        dot: 'bg-success'
      };
    return { text: t('kpi.insights.settings.noAlert'), dot: 'bg-muted-foreground/40' };
  });
</script>

<SettingsSection title={t('kpi.insights.settings.charts')} description={t('kpi.insights.settings.chartsHint')} card={!settings?.charts.length}>
  {#if !settings}
    <Skeleton class="h-24 w-full" />
  {:else if settings.error}
    <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border border-dashed bg-card p-3">
      <p class="text-sm text-muted-foreground">{settings.error}</p>
      <Button variant="outline" size="sm" href="/frappe/einstellungen">{t('kpi.insights.settings.setup')}</Button>
    </div>
  {:else if !settings.charts.length}
    <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border border-dashed bg-card p-3">
      <p class="text-sm text-muted-foreground">{t('kpi.insights.settings.noCharts')}</p>
      {#if home}
        <Button variant="outline" size="sm" href={home} target="_blank" rel="noopener noreferrer">
          <ExternalLink size={16} class="mr-1" />{t('kpi.insights.open')}
        </Button>
      {/if}
    </div>
  {:else}
    <ul class="divide-y rounded-lg border bg-card">
      {#each settings.charts as chart (chart.name)}
        {@const link = safeWebUrl(chart.url)}
        <li class="flex items-center justify-between gap-2 p-3 text-sm">
          <label class="flex min-w-0 flex-1 items-center gap-3">
            <Switch checked={!!chart.released} disabled={busy} onCheckedChange={(on) => toggle(chart.name, on)} aria-label={chart.title} />
            <span class="min-w-0">
              <span class="block truncate">{chart.title}</span>
              <span class="block truncate text-xs text-muted-foreground">
                {chart.supported ? chart.chart_type : t('kpi.insights.settings.onlyInInsights', { kind: chart.chart_type })}
              </span>
            </span>
          </label>
          {#if link}
            <Hint text={t('kpi.insights.open')}>
              <Button variant="ghost" size="icon-sm" href={link} target="_blank" rel="noopener noreferrer" aria-label={t('kpi.insights.open')}>
                <ExternalLink size={16} />
              </Button>
            </Hint>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
</SettingsSection>

<SettingsSection title={t('kpi.insights.settings.alerts')} description={t('kpi.insights.settings.alertsHint')}>
  {#if !settings}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label for="insights-webhook-url">{t('kpi.insights.settings.url')}</Label>
        <div class="flex gap-2">
          <Input id="insights-webhook-url" readonly value={settings.webhook_url} class="font-mono text-xs" />
          <Hint text={t('kpi.insights.settings.copy')}>
            <Button variant="ghost" size="icon" aria-label={t('kpi.insights.settings.copy')} onclick={() => copy(settings!.webhook_url)}>
              <Copy size={16} />
            </Button>
          </Hint>
        </div>
      </div>
      <div class="space-y-1.5">
        <Label for="insights-webhook-secret">{t('kpi.insights.settings.secret')}</Label>
        <div class="flex gap-2">
          <Input id="insights-webhook-secret" readonly value={settings.secret ? `Bearer ${settings.secret}` : '••••••••••••'} class="font-mono text-xs" />
          {#if settings.secret}
            <Hint text={t('kpi.insights.settings.copy')}>
              <Button variant="ghost" size="icon" aria-label={t('kpi.insights.settings.copy')} onclick={() => copy(`Bearer ${settings!.secret}`)}>
                <Copy size={16} />
              </Button>
            </Hint>
          {:else}
            <Hint text={t('kpi.insights.settings.show')}>
              <Button variant="ghost" size="icon" disabled={busy} aria-label={t('kpi.insights.settings.show')} onclick={() => run(showSecret)}>
                <Eye size={16} />
              </Button>
            </Hint>
          {/if}
        </div>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex min-w-0 items-center gap-2 text-sm">
          <Hint text={alertState.text}>
            <span class="inline-block size-2 shrink-0 rounded-full {alertState.dot}" role="img" aria-label={alertState.text}></span>
          </Hint>
          <span class="truncate text-muted-foreground">{t('kpi.insights.settings.received', { count: settings.alerts_received })}</span>
        </div>
        <Button variant="ghost" size="sm" disabled={busy} onclick={renew}>
          <KeyRound size={16} class="mr-1" />{t('kpi.insights.settings.renew')}
        </Button>
      </div>
    </div>
  {/if}
</SettingsSection>
