<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ArrowUpCircle, ExternalLink, History, Pencil, Play, Plus, Trash2 } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadEvents, type ModuleEvent } from '#core/api/events.ts';
  import {
    installTemplate,
    loadAutomations,
    loadLastRuns,
    removeAutomation,
    setAutomationActive,
    templateKey,
    updateAutomation,
    type Automation,
    type AutomationRun,
    type AutomationTemplate,
    type AutomationsOverview
  } from '../lib/api';
  import RunsDialog from '../components/RunsDialog.svelte';
  import RuleDialog from '../components/RuleDialog.svelte';
  import RuleRunsDialog from '../components/RuleRunsDialog.svelte';
  import ExternalAutomations from '../components/ExternalAutomations.svelte';
  import { deleteRule, loadRules, runRuleNow, setRuleEnabled, type Rule, type RulesOverview } from '../lib/rules';

  /**
   * Die App „Automationen“: was eingeschaltet ist, und die Vorlagen, die zu den Modulen passen.
   * Bearbeitet wird im Programm selbst (n8n) - der Knopf öffnet den Workflow dort.
   */

  let data = $state<AutomationsOverview | null>(null);
  let events = $state<ModuleEvent[]>([]);
  let error = $state('');
  let busy = $state('');
  /** Der letzte Lauf je Automation - nachgeladen, weil er aus dem Programm kommt und dauern kann. */
  let lastRuns = $state<Record<string, { run: AutomationRun | null; error: string }>>({});
  let runsOpen = $state(false);
  let runsFor = $state<Automation | null>(null);
  let rules = $state<RulesOverview>({ rules: [], tools: [] });
  let ruleOpen = $state(false);
  let ruleEditing = $state<Rule | null>(null);
  let ruleRunsOpen = $state(false);
  let ruleRunsFor = $state<Rule | null>(null);

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      [data, events, rules] = await Promise.all([loadAutomations(), loadEvents().then((r) => r.events), loadRules()]);
    } catch (e) {
      error = (e as Error).message;
      return;
    }
    refreshRuns();
  });

  function refreshRuns() {
    loadLastRuns()
      .then((runs) => (lastRuns = runs))
      .catch(() => (lastRuns = {}));
  }

  const lastRun = (automation: Automation) => lastRuns[String(automation.id)]?.run ?? null;

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');
  const providerLabel = (name: string) => {
    const found = data?.providers.find((p) => p.name === name);
    return found ? t(found.label) : name;
  };
  const moduleLabel = (id: string) => modules.find(id)?.label ?? id;
  const title = (provider: string, template: string) => t(templateKey(provider, template, 'title'));

  let notReady = $derived(data?.providers.filter((p) => !p.ready) ?? []);
  let catalog = $derived(data?.catalog.filter((entry) => !entry.installed) ?? []);

  function eventNames(names: string[]) {
    return names.map((name) => {
      const found = events.find((event) => event.name === name);
      return found ? t(found.label) : name;
    });
  }

  function templateHint(entry: AutomationTemplate) {
    const lines = [t(templateKey(entry.provider, entry.id, 'description'))];
    lines.push(entry.events.length ? t('automationen.trigger.events', { events: eventNames(entry.events).join(', ') }) : t('automationen.trigger.schedule'));
    if (entry.setup.length) {
      const items = entry.setup.map((key) => t(`automationen.${entry.provider}.setup.${key}`)).join(', ');
      lines.push(t('automationen.setup', { provider: providerLabel(entry.provider), items }));
    }
    return lines.join(' · ');
  }

  function stateText(automation: Automation) {
    const provider = providerLabel(automation.provider);
    if (!automation.available) return t('automationen.state.unavailable', { provider });
    if (automation.problem) return t('automationen.state.problem', { provider, problem: automation.problem });
    if (!automation.active) return t('automationen.state.off');
    const run = lastRun(automation);
    if (run?.status === 'error') return t('automationen.state.lastRunFailed', { when: when(run.started_at) });
    if (run?.status === 'success') return t('automationen.state.lastRunOk', { when: when(run.started_at) });
    if (automation.local) return t('automationen.state.rule');
    const hook = automation.webhook;
    if (!hook) return t('automationen.state.schedule', { provider });
    if (!hook.enabled && hook.disabled_reason) return hook.disabled_reason;
    if (hook.last_delivery_ok === null) return t('automationen.state.never');
    return t(hook.last_delivery_ok ? 'automationen.state.ok' : 'automationen.state.failed', { when: when(hook.last_delivery_at) });
  }

  function dot(automation: Automation) {
    if (automation.available && automation.problem) return 'bg-warning';
    if (!automation.available || !automation.active) return 'bg-muted-foreground/40';
    if (lastRun(automation)?.status === 'error') return 'bg-destructive';
    const hook = automation.webhook;
    if (hook && (hook.last_delivery_ok === false || (!hook.enabled && hook.disabled_reason))) return 'bg-destructive';
    return 'bg-success';
  }

  async function add(entry: AutomationTemplate) {
    busy = entry.id;
    try {
      data = await installTemplate(entry.provider, entry.id);
      const added = data.automations.find((a) => a.provider === entry.provider && a.template === entry.id);
      if (added && !added.active) toast.warning(t('automationen.addedOff', { provider: providerLabel(entry.provider) }));
      else toast.success(t('automationen.added'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  async function toggle(automation: Automation, active: boolean) {
    try {
      data = await setAutomationActive(automation.id, active);
      toast.success(t(active ? 'automationen.switchedOn' : 'automationen.switchedOff'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function update(automation: Automation) {
    busy = `update-${automation.id}`;
    try {
      const result = await updateAutomation(automation.id);
      data = result;
      if (result.mode === 'copied') toast.warning(t('automationen.updatedCopy', { provider: providerLabel(automation.provider) }));
      else toast.success(t('automationen.updated'));
      refreshRuns();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = '';
    }
  }

  const DAY_KEYS = [0, 1, 2, 3, 4, 5, 6];

  function ruleSummary(rule: Rule) {
    const when =
      rule.trigger === 'schedule'
        ? t('automationen.rules.summarySchedule', {
            time: rule.time,
            days: rule.weekdays.length === 7 ? t('automationen.rules.everyDay') : DAY_KEYS.filter((d) => rule.weekdays.includes(d)).map((d) => t(`automationen.rules.day.${d}`)).join(', ')
          })
        : eventNames([rule.event])[0];
    const tool = rules.tools.find((entry) => entry.name === rule.config.tool);
    const then = rule.action === 'tool' && tool ? tool.title : t(`automationen.rules.action.${rule.action}`);
    return `${when} → ${then}`;
  }

  function ruleState(rule: Rule) {
    if (!rule.enabled) return t('automationen.state.off');
    if (rule.last_ok === null) return t('automationen.rules.never');
    return rule.last_ok
      ? t('automationen.state.lastRunOk', { when: when(rule.last_run_at) })
      : `${t('automationen.state.lastRunFailed', { when: when(rule.last_run_at) })}: ${rule.last_error}`;
  }

  const ruleDot = (rule: Rule) =>
    !rule.enabled || rule.last_ok === null ? 'bg-muted-foreground/40' : rule.last_ok ? 'bg-success' : 'bg-destructive';

  async function toggleRule(rule: Rule, enabled: boolean) {
    try {
      rules = await setRuleEnabled(rule.id, enabled);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function runRule(rule: Rule) {
    const ok = await confirmAction({
      title: t('automationen.rules.runNow.title'),
      description: t('automationen.rules.runNow.description'),
      confirmLabel: t('automationen.rules.runNow')
    });
    if (!ok) return;
    try {
      const run = await runRuleNow(rule.id);
      if (run.state === 'done') toast.success(t('automationen.rules.runNow.ok', { result: run.result }));
      else toast.error(t('automationen.rules.runNow.failed', { error: run.error }));
      rules = await loadRules();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function removeRule(rule: Rule) {
    const ok = await confirmAction({
      title: t('automationen.rules.delete.title'),
      description: t('automationen.rules.delete.description'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      rules = await deleteRule(rule.id);
      toast.success(t('automationen.rules.deleted'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove(automation: Automation) {
    const ok = await confirmAction({
      title: t('automationen.remove.title'),
      description: t('automationen.remove.description', { provider: providerLabel(automation.provider) }),
      confirmLabel: t('automationen.remove'),
      destructive: true
    });
    if (!ok) return;
    try {
      data = await removeAutomation(automation.id);
      toast.success(t('automationen.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('automationen.overview')}</h1>

    {#if error}
      <p class="text-sm text-destructive">{error}</p>
    {:else if !data}
      <Skeleton class="h-40 w-full" />
    {:else}
      {#if !data.providers.length}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('automationen.noProvider')}</div>
      {/if}
      {#each notReady as provider (provider.name)}
        <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed bg-card p-4 sm:p-5">
          <p class="text-sm text-muted-foreground">{t('automationen.notConnected', { provider: t(provider.label) })}</p>
          <Button href="/automationen/einstellungen">{t('automationen.connect')}</Button>
        </div>
      {/each}

      <section class="space-y-4">
        <h2 class="text-lg font-semibold tracking-tight">{t('automationen.installed')}</h2>
        {#if data.automations.length}
          <ul class="divide-y rounded-lg border bg-card">
            {#each data.automations as automation (automation.id)}
              <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm sm:px-4">
                <div class="flex min-w-0 items-center gap-2">
                  <Hint text={stateText(automation)}>
                    <span class="inline-block size-2 shrink-0 rounded-full {dot(automation)}" role="img" aria-label={stateText(automation)}></span>
                  </Hint>
                  <div class="min-w-0">
                    <p class="truncate font-medium">{title(automation.provider, automation.template)}</p>
                    <p class="truncate text-xs text-muted-foreground">
                      {moduleLabel(automation.template.split('.')[0])} · {providerLabel(automation.provider)}
                    </p>
                  </div>
                </div>
                <div class="flex items-center gap-2">
                  {#if automation.update_available}
                    <Hint text={t('automationen.update', { version: automation.latest_version })}>
                      <Button
                        variant="ghost"
                        size="icon"
                        disabled={!automation.available || busy === `update-${automation.id}`}
                        aria-label={t('automationen.update', { version: automation.latest_version })}
                        onclick={() => update(automation)}
                      >
                        <ArrowUpCircle size={16} />
                      </Button>
                    </Hint>
                  {/if}
                  <Hint text={t('automationen.active')}>
                    <Switch
                      checked={automation.active}
                      disabled={!automation.available}
                      onCheckedChange={(on) => toggle(automation, on)}
                      aria-label={t('automationen.active')}
                    />
                  </Hint>
                  {#if automation.has_runs}
                    <Hint text={t('automationen.runs')}>
                      <Button variant="ghost" size="icon" aria-label={t('automationen.runs')} onclick={() => { runsFor = automation; runsOpen = true; }}>
                        <History size={16} />
                      </Button>
                    </Hint>
                  {/if}
                  {#if automation.edit_url}
                    <Hint text={t('automationen.edit', { provider: providerLabel(automation.provider) })}>
                      <Button
                        variant="ghost"
                        size="icon"
                        href={automation.edit_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        aria-label={t('automationen.edit', { provider: providerLabel(automation.provider) })}
                      >
                        <ExternalLink size={16} />
                      </Button>
                    </Hint>
                  {/if}
                  <Hint text={t('automationen.remove')}>
                    <Button variant="ghost" size="icon" disabled={!automation.available} aria-label={t('automationen.remove')} onclick={() => remove(automation)}>
                      <Trash2 size={16} />
                    </Button>
                  </Hint>
                </div>
              </li>
            {/each}
          </ul>
        {:else}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('automationen.installed.empty')}</div>
        {/if}
      </section>

      <section class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-1.5">
            <h2 class="text-lg font-semibold tracking-tight">{t('automationen.rules.title')}</h2>
            <InfoHint text={t('automationen.rules.hint')} />
          </div>
          <Button variant="outline" size="sm" disabled={!events.length} onclick={() => { ruleEditing = null; ruleOpen = true; }}>
            <Plus size={16} class="mr-1" />{t('automationen.rules.add')}
          </Button>
        </div>
        {#if rules.rules.length}
          <ul class="divide-y rounded-lg border bg-card">
            {#each rules.rules as rule (rule.id)}
              <li class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm sm:px-4">
                <div class="flex min-w-0 items-center gap-2">
                  <Hint text={ruleState(rule)}>
                    <span class="inline-block size-2 shrink-0 rounded-full {ruleDot(rule)}" role="img" aria-label={ruleState(rule)}></span>
                  </Hint>
                  <div class="min-w-0">
                    <p class="truncate font-medium">{rule.name}</p>
                    <p class="truncate text-xs text-muted-foreground">{ruleSummary(rule)}</p>
                  </div>
                </div>
                <div class="flex items-center gap-2">
                  <Hint text={t('automationen.active')}>
                    <Switch checked={rule.enabled} onCheckedChange={(on) => toggleRule(rule, on)} aria-label={t('automationen.active')} />
                  </Hint>
                  <Hint text={t('automationen.rules.runNow')}>
                    <Button variant="ghost" size="icon" aria-label={t('automationen.rules.runNow')} onclick={() => runRule(rule)}><Play size={16} /></Button>
                  </Hint>
                  <Hint text={t('automationen.runs')}>
                    <Button variant="ghost" size="icon" aria-label={t('automationen.runs')} onclick={() => { ruleRunsFor = rule; ruleRunsOpen = true; }}>
                      <History size={16} />
                    </Button>
                  </Hint>
                  <Hint text={t('automationen.rules.edit')}>
                    <Button variant="ghost" size="icon" aria-label={t('automationen.rules.edit')} onclick={() => { ruleEditing = rule; ruleOpen = true; }}>
                      <Pencil size={16} />
                    </Button>
                  </Hint>
                  <Hint text={t('common.delete')}>
                    <Button variant="ghost" size="icon" aria-label={t('common.delete')} onclick={() => removeRule(rule)}><Trash2 size={16} /></Button>
                  </Hint>
                </div>
              </li>
            {/each}
          </ul>
        {:else}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('automationen.rules.empty')}</div>
        {/if}
      </section>

      <ExternalAutomations />

      <section class="space-y-4">
        <h2 class="text-lg font-semibold tracking-tight">{t('automationen.catalog')}</h2>
        {#if catalog.length}
          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {#each catalog as entry (`${entry.provider}:${entry.id}`)}
              {@const ready = data.providers.find((p) => p.name === entry.provider)?.ready}
              <div class="flex flex-col justify-between gap-4 rounded-lg border bg-card p-4 sm:p-5">
                <div class="space-y-1.5">
                  <div class="flex items-start gap-1.5">
                    <h3 class="text-sm font-medium">{title(entry.provider, entry.id)}</h3>
                    <InfoHint text={templateHint(entry)} />
                  </div>
                  <div class="flex flex-wrap gap-2">
                    {#if moduleLabel(entry.module) !== providerLabel(entry.provider)}
                      <Badge variant="secondary">{moduleLabel(entry.module)}</Badge>
                    {/if}
                    <Badge variant="outline">{providerLabel(entry.provider)}</Badge>
                  </div>
                </div>
                <div>
                  <Button variant="outline" size="sm" disabled={!ready || busy === entry.id} onclick={() => add(entry)}>
                    <Plus size={16} class="mr-1" />{t('automationen.add')}
                  </Button>
                </div>
              </div>
            {/each}
          </div>
        {:else}
          <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('automationen.catalog.empty')}</div>
        {/if}
      </section>
    {/if}
  </div>
</PageShell>

<RunsDialog
  bind:open={runsOpen}
  automationId={runsFor?.id ?? null}
  title={runsFor ? title(runsFor.provider, runsFor.template) : ''}
  provider={runsFor ? providerLabel(runsFor.provider) : ''}
/>

<RuleDialog bind:open={ruleOpen} rule={ruleEditing} {events} tools={rules.tools} onsaved={(overview) => (rules = overview)} />
<RuleRunsDialog bind:open={ruleRunsOpen} ruleId={ruleRunsFor?.id ?? null} title={ruleRunsFor?.name ?? ''} />
