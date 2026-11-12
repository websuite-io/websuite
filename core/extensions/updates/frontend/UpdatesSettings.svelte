<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RefreshCw, ShieldAlert } from '@lucide/svelte';
  import { loadEdition, type EditionStatus } from '#core/api/edition.ts';
  import { Alert, AlertDescription } from '#design/ui/alert/index.ts';
  import { Badge } from '#design/ui/badge/index.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import { Skeleton } from '#design/ui/skeleton/index.ts';
  import { Switch } from '#design/ui/switch/index.ts';
  import { ToggleGroup, type ToggleOption } from '#design/ui/toggle-group/index.ts';
  import Hint from '#design/Hint.svelte';
  import InfoHint from '#design/InfoHint.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { adoptVersion, loadUpdates, requestUpdate, saveUpdates, type Channel, type Policy, type UpdatesOverview, type Way } from './api';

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
    { value: 'alpha', label: t('core.updates.channel.alpha'), hint: t('core.updates.channel.alpha.hint') },
    { value: 'beta', label: t('core.updates.channel.beta'), hint: t('core.updates.channel.beta.hint') },
    { value: 'business', label: t('core.updates.channel.business'), hint: t('core.updates.channel.business.hint') },
    { value: 'community', label: t('core.updates.channel.community'), hint: t('core.updates.channel.community.hint') }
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

  // Community: welche Version Business schon hat (Warnung ohne Schlüssel) - ohne Antwort einfach nichts.
  let ahead = $state<EditionStatus['business_ahead']>(null);
  let role = $state<EditionStatus['role']>('production');
  onMount(() => {
    void refresh();
    loadEdition()
      .then((edition) => {
        ahead = edition.business_ahead;
        role = edition.role;
      })
      .catch(() => {});
  });

  /** Beta auf dem Produktivserver geht - aber nur nach einer Frage. */
  async function choose(channel: Channel) {
    if (channel === 'beta' && role !== 'test') {
      const ok = await confirmAction({
        title: t('core.updates.beta.confirm.title'),
        description: t('core.updates.beta.confirm.text'),
        confirmLabel: t('core.updates.beta.confirm.ok')
      });
      if (!ok) return;
    }
    await save(channel, channel !== 'community');
  }

  async function adopt(version: string) {
    const ok = await confirmAction({
      title: t('core.updates.adopt.confirm.title', { version }),
      description: t('core.updates.adopt.confirm.text'),
      confirmLabel: t('core.updates.adopt')
    });
    if (!ok) return;
    busy = true;
    try {
      await adoptVersion(version);
      toast.success(t('core.updates.requested'));
      await refresh();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }
  onDestroy(() => clearTimeout(timer));

  const WAYS: ToggleOption<Way>[] = [
    { value: 'direct', label: t('core.updates.way.direct'), hint: t('core.updates.way.direct.hint') },
    { value: 'test', label: t('core.updates.way.test'), hint: t('core.updates.way.test.hint') }
  ];

  async function save(channel: Channel, auto: boolean, policy?: Partial<Policy>) {
    busy = true;
    try {
      data = await saveUpdates(channel, auto, policy);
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
            options={CHANNELS.filter((c) => (data?.channels ?? ['business', 'community']).includes(c.value))}
            value={data.channel}
            disabled={busy || active}
            onchange={choose}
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

        {#if data.policy_allowed && data.policy}
          {#each ['security', 'features'] as const as kind (kind)}
            <div class="space-y-1.5">
              <div class="flex items-center gap-1.5">
                <Label>{t(`core.updates.way.${kind}`)}</Label>
                <InfoHint text={t(`core.updates.way.${kind}.hint`)} />
              </div>
              <ToggleGroup
                label={t(`core.updates.way.${kind}`)}
                options={WAYS}
                value={data.policy[kind]}
                disabled={busy || active}
                onchange={(way) => data && save(data.channel, data.auto, { [kind]: way })}
              />
            </div>
          {/each}
        {/if}
      {/if}

      {#if ahead}
        <div class="flex items-start gap-2 text-sm text-muted-foreground">
          <Hint text={t('edition.ahead.delay')}>
            <span class="mt-1.5 inline-block size-2 shrink-0 rounded-full bg-muted-foreground/60" role="img" aria-label={t('edition.ahead.delay')}></span>
          </Hint>
          <span class="min-w-0 flex-1">
            {t('edition.ahead', { version: ahead.version, since: ahead.business_since_days, days: ahead.community_in_days })}
            {#if ahead.security}
              <Hint text={t('edition.ahead.security')}>
                <ShieldAlert class="inline size-4 align-text-bottom text-warning-subtle-foreground" aria-label={t('edition.ahead.security')} />
              </Hint>
            {/if}
          </span>
        </div>
      {/if}

      {#if data.test_server?.adoptable && data.managed && !data.container}
        <div class="flex flex-wrap items-center gap-2 text-sm">
          <Hint text={t('core.updates.test.hint', { time: time(data.test_server.last_seen) })}>
            <span class="inline-block size-2 shrink-0 rounded-full bg-primary" role="img" aria-label={t('core.updates.test.hint', { time: time(data.test_server.last_seen) })}></span>
          </Hint>
          <span class="min-w-0 flex-1 text-muted-foreground">{t('core.updates.test', { version: data.test_server.version })}</span>
          <Button variant="outline" size="sm" disabled={busy || active} onclick={() => data?.test_server && adopt(data.test_server.version)}>
            {t('core.updates.adopt')}
          </Button>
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
