<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ExternalLink } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadExternal, setExternalEnabled, type ExternalAutomation, type ExternalGroup } from '../lib/api';

  /**
   * Was in den Programmen selbst angelegt ist (`GET /api/automationen/external`) - etwa die
   * Benachrichtigungen, Zuweisungsregeln und Zeitpläne in Frappe. Ein Abschnitt je Programm, das so
   * etwas meldet; schalten nur, was das Programm erlaubt, bearbeiten immer dort.
   */
  const FIRST = 10;

  let groups = $state<ExternalGroup[]>([]);
  let all = $state<Record<string, boolean>>({});

  onMount(async () => {
    groups = (await loadExternal().catch(() => null))?.providers ?? [];
  });

  const when = (value: string) => (value ? new Date(value).toLocaleString(language.locale) : '');

  function stateText(item: ExternalAutomation) {
    const parts = [item.enabled ? t('automationen.external.on') : t('automationen.state.off')];
    if (item.last_error) parts.push(item.last_error);
    else if (item.last_run_at) parts.push(t('automationen.external.lastRun', { when: when(item.last_run_at) }));
    return parts.join(' · ');
  }

  const dot = (item: ExternalAutomation) =>
    item.last_error ? 'bg-destructive' : item.enabled ? 'bg-success' : 'bg-muted-foreground/40';

  const line = (item: ExternalAutomation) => [t(item.kind), item.subject, item.app].filter(Boolean).join(' · ');

  async function toggle(item: ExternalAutomation, enabled: boolean) {
    try {
      const fresh = (await setExternalEnabled(item.provider, item.id, enabled)).providers;
      groups = fresh;
      toast.success(t(enabled ? 'automationen.switchedOn' : 'automationen.switchedOff'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

{#each groups as group (group.provider)}
  {@const shown = all[group.provider] ? group.items : group.items.slice(0, FIRST)}
  <section class="space-y-4">
    <div class="flex items-center gap-1.5">
      <h2 class="text-lg font-semibold tracking-tight">{t('automationen.external.title', { provider: t(group.label) })}</h2>
      <InfoHint text={t('automationen.external.hint', { provider: t(group.label) })} />
    </div>
    {#if group.error}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{group.error}</div>
    {:else if group.items.length}
      <ul class="divide-y rounded-lg border bg-card">
        {#each shown as item (item.id)}
          {@const href = safeWebUrl(item.url)}
          <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm sm:px-4">
            <div class="flex min-w-0 items-center gap-2">
              <Hint text={stateText(item)}>
                <span class="inline-block size-2 shrink-0 rounded-full {dot(item)}" role="img" aria-label={stateText(item)}></span>
              </Hint>
              <div class="min-w-0">
                <p class="truncate font-medium">{item.name}</p>
                <p class="truncate text-xs text-muted-foreground">{line(item)}</p>
              </div>
              {#if item.detail}<InfoHint text={item.detail} />{/if}
            </div>
            <div class="flex items-center gap-2">
              <Hint text={item.switchable ? t('automationen.active') : t('automationen.external.switchThere', { provider: t(group.label) })}>
                <Switch
                  checked={item.enabled}
                  disabled={!item.switchable}
                  onCheckedChange={(on) => toggle(item, on)}
                  aria-label={t('automationen.active')}
                />
              </Hint>
              {#if href}
                <Hint text={t('automationen.edit', { provider: t(group.label) })}>
                  <Button
                    variant="ghost"
                    size="icon"
                    {href}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label={t('automationen.edit', { provider: t(group.label) })}
                  >
                    <ExternalLink size={16} />
                  </Button>
                </Hint>
              {/if}
            </div>
          </li>
        {/each}
      </ul>
      {#if group.items.length > FIRST && !all[group.provider]}
        <Button variant="ghost" size="sm" onclick={() => (all = { ...all, [group.provider]: true })}>
          {t('automationen.external.showAll', { count: group.items.length })}
        </Button>
      {/if}
    {:else}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('automationen.external.empty', { provider: t(group.label) })}</div>
    {/if}
  </section>
{/each}
