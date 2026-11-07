<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RefreshCw } from '@lucide/svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadUpdates, requestUpdate, saveUpdates, type Channel, type UpdatesOverview } from './api';

  /**
   * Kanal und Updates des Servers (`docs/roadmap/v1-3/kanaele.md`) - nur für Administratoren.
   *
   * Die App aktualisiert nicht selbst: sie legt Wunsch und Auftrag ab, `modulstack-update`
   * (root, systemd) führt aus. Solange ein Auftrag offen ist oder läuft, fragt die Seite alle
   * drei Sekunden nach; beim Neustart des Servers fällt eine Antwort aus, das ist erwartet.
   */
  /** `embedded`: im Kasten von Einstellungen → Über - die Version steht dort schon darüber. */
  let { embedded = false }: { embedded?: boolean } = $props();

  let data = $state<UpdatesOverview | null>(null);
  let error = $state('');
  let busy = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  const CHANNELS: ToggleOption<Channel>[] = [
    { value: 'beta', label: t('core.updates.channel.beta'), hint: t('core.updates.channel.beta.hint') },
    { value: 'release', label: t('core.updates.channel.release'), hint: t('core.updates.channel.release.hint') }
  ];

  let active = $derived(
    data !== null && (data.requested || data.status?.state === 'running' || data.status?.state === 'checking')
  );

  async function refresh(remote = false) {
    try {
      data = await loadUpdates(remote);
      error = '';
    } catch (e) {
      // Während des Neustarts antwortet der Server kurz nicht - dann einfach weiter fragen.
      if (!active) error = e instanceof Error ? e.message : String(e);
    }
    clearTimeout(timer);
    if (active) timer = setTimeout(() => refresh(), 3000);
  }

  onMount(() => refresh());
  onDestroy(() => clearTimeout(timer));

  async function save(channel: Channel, auto: boolean) {
    busy = true;
    try {
      data = await saveUpdates(channel, auto);
      toast.success(t('core.updates.saved'));
    } catch (e) {
      toast.error(t('core.updates.failedToast', { error: e instanceof Error ? e.message : String(e) }));
    } finally {
      busy = false;
    }
  }

  async function run() {
    busy = true;
    try {
      await requestUpdate();
      toast.success(t('core.updates.requested'));
      await refresh();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  const time = (iso?: string) => (iso ? new Date(iso).toLocaleString(language.locale) : '');

  let stateText = $derived.by(() => {
    const status = data?.status;
    if (!status) return '';
    const text =
      status.state === 'checking'
        ? t('core.updates.state.checking')
        : t(`core.updates.state.${status.state}`, { version: status.target });
    return t('core.updates.state.at', { text, time: time(status.at) });
  });
  let stateColor = $derived(
    data?.status?.state === 'failed'
      ? 'bg-destructive'
      : active
        ? 'bg-primary animate-pulse'
        : data?.status?.state === 'done' || data?.status?.state === 'current'
          ? 'bg-success'
          : 'bg-muted-foreground/40'
  );
  let channelLabel = $derived(data ? t(`core.updates.channel.${data.channel}`) : '');
</script>

{#snippet content()}
  {#if error}
    <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>
  {:else if !data}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      <div class="flex flex-wrap items-center gap-2">
        {#if !embedded}
          <span class="text-sm font-medium">{t('core.updates.installed')}</span>
          <Badge variant="outline" class="font-mono">{data.running ?? t('core.updates.unknown')}</Badge>
        {/if}
        {#if stateText}
          <Hint text={data.status?.message ? `${stateText} – ${data.status.message}` : stateText}>
            <span class="inline-block size-2 shrink-0 rounded-full {stateColor}" role="img" aria-label={stateText}></span>
          </Hint>
        {/if}
        <span class="min-w-0 flex-1 truncate text-sm text-muted-foreground">
          {#if !data.reachable}
            {t('core.updates.unreachable')}
          {:else if !data.latest}
            {t('core.updates.none')}
          {:else if data.waiting}
            {t('core.updates.waiting', { channel: channelLabel, version: data.running ?? '' })}
          {:else if data.newer}
            {t('core.updates.latest', { version: data.latest })}
          {:else}
            {t('core.updates.current')}
          {/if}
        </span>
      </div>

      <!-- Im Container gibt es keinen Kanal und kein Update aus der App: es kommt mit dem Image. -->
      {#if !data.container}
        <div class="space-y-1.5">
          <Label>{t('core.updates.channel')}</Label>
          <ToggleGroup
            label={t('core.updates.channel')}
            options={CHANNELS}
            value={data.channel === 'alpha' ? 'beta' : data.channel}
            disabled={busy || active}
            onchange={(channel) => save(channel, channel === 'release' ? false : true)}
          />
        </div>

        <div class="flex items-center gap-2">
          <Switch
            id="updates-auto"
            checked={data.auto}
            disabled={busy || active}
            onCheckedChange={(auto) => data && save(data.channel, auto)}
          />
          <Label for="updates-auto">{t('core.updates.auto')}</Label>
          <InfoHint text={t('core.updates.auto.hint')} />
        </div>
      {/if}

      {#if data.blocked_by?.length && !data.container}
        <div class="flex items-center gap-1.5 text-sm text-warning-subtle-foreground">
          {t('core.updates.blocked', { modules: data.blocked_by.map((m) => m.label).join(', ') })}
          <InfoHint text={t('core.updates.blocked.hint')} />
        </div>
      {/if}

      {#if data.status?.scripts_outdated}
        <p class="text-sm text-muted-foreground">{t('core.updates.scripts')}</p>
      {/if}

      <div class="flex flex-wrap items-center gap-2">
        {#if data.container}
          <span class="text-sm text-muted-foreground">
            {t('core.updates.container.before')} <code class="font-mono text-xs">docker compose pull</code>
            {t('core.updates.container.and')} <code class="font-mono text-xs">docker compose up -d</code>{t('core.updates.container.after')}
          </span>
        {:else if data.managed}
          <Button variant="outline" disabled={busy || active || !data.newer} onclick={run}>
            {t('core.updates.run')}
          </Button>
        {:else}
          <span class="text-sm text-muted-foreground">{t('core.updates.unmanaged')}</span>
          <InfoHint text={t('core.updates.unmanaged.hint')} />
        {/if}
        <Hint text={t('core.updates.check')}>
          <Button variant="ghost" size="icon-sm" aria-label={t('core.updates.check')} disabled={busy || active} onclick={() => refresh(true)}>
            <RefreshCw class="size-4" />
          </Button>
        </Hint>
      </div>
    </div>
  {/if}
{/snippet}

{#if embedded}
  {@render content()}
{:else}
  <SettingsSection title={t('core.updates.title')} description={t('core.updates.description')}>
    {@render content()}
  </SettingsSection>
{/if}
