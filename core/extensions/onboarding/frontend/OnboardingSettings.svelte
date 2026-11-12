<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { invalidateAll } from '$app/navigation';
  import { currentUser } from '#core/auth/auth.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { Switch } from '#design/ui/switch/index.ts';
  import Hint from '#design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { stepsFor } from '#core/shell/onboarding.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { loadTeam } from './api';
  import {
    dropSamples,
    isOff,
    isOpen,
    onboarding,
    refresh,
    refreshSamples,
    restartModule,
    samples,
    sampleState,
    setModule
  } from './progress.svelte';

  /** Einstellungen → Mein Konto → Onboarding: je Modul der Stand und „Neu starten“. */
  let busy = $state(false);

  const groups = $derived.by(() => {
    const mine = stepsFor(modules.onboardingSteps, $currentUser);
    const byModule = new Map<string, typeof mine>();
    for (const step of mine) byModule.set(step.module, [...(byModule.get(step.module) ?? []), step]);
    return [...byModule].map(([module, steps]) => ({
      module,
      label: t(modules.find(module)?.label ?? module),
      total: steps.length,
      done: onboarding.data ? steps.filter((s) => !isOpen(s.id)).length : 0
    }));
  });

  /** Je Modul der Anteil erledigter Schritte im Team - nur Administratoren, nur Zahlen. */
  let team = $state<Record<string, { percent: number; members: number }>>({});

  onMount(() => {
    void refresh();
    if (!$currentUser?.is_staff) return;
    void refreshSamples();
    const steps = modules.onboardingSteps;
    loadTeam(steps.map((s) => s.id))
      .then((answer) => {
        const out: Record<string, { percent: number; members: number }> = {};
        for (const module of new Set(steps.map((s) => s.module))) {
          const mine = steps.filter((s) => s.module === module);
          const done = mine.reduce((sum, s) => sum + (answer.steps[s.id] ?? 0), 0);
          const possible = mine.length * answer.members;
          out[module] = { percent: possible ? Math.round((100 * done) / possible) : 0, members: answer.members };
        }
        team = out;
      })
      .catch(() => {});
  });

  /** Für Administratoren: alle Module mit ersten Schritten, nicht nur die eigenen Rechte. */
  const allModules = $derived(
    [...new Set(modules.onboardingSteps.map((s) => s.module))].map((module) => ({
      module,
      label: t(modules.find(module)?.label ?? module)
    }))
  );

  async function toggle(module: string, enabled: boolean) {
    busy = true;
    try {
      await setModule(module, enabled);
      toast.success(t('core.onboarding.settings.saved'));
    } catch (e) {
      toast.error(t('core.onboarding.failed', { error: e instanceof Error ? e.message : String(e) }));
    } finally {
      busy = false;
    }
  }

  /** Angelegte Beispieldaten entfernen - auch, wenn die Checkliste des Moduls schon erledigt ist. */
  async function removeSamples(module: string, label: string) {
    const ok = await confirmAction({
      title: t('core.onboarding.samples.remove.title', { module: label }),
      description: t('core.onboarding.samples.remove.text'),
      confirmLabel: t('core.onboarding.samples.remove'),
      destructive: true
    });
    if (!ok) return;
    busy = true;
    try {
      await dropSamples(module);
      toast.success(t('core.onboarding.samples.removed'));
      await invalidateAll();
    } catch (e) {
      toast.error(t('core.onboarding.failed', { error: e instanceof Error ? e.message : String(e) }));
    } finally {
      busy = false;
    }
  }

  async function restart(module = '') {
    busy = true;
    try {
      await restartModule(module);
      // „Später“ der Sitzung gilt nach einem Neustart nicht mehr.
      try {
        sessionStorage.removeItem('core.onboarding.later');
      } catch {
        /* ohne Speicher nichts zu tun */
      }
      toast.success(t('core.onboarding.settings.restarted'));
    } catch (e) {
      toast.error(t('core.onboarding.failed', { error: e instanceof Error ? e.message : String(e) }));
    } finally {
      busy = false;
    }
  }
</script>

<div class="space-y-8">
<SettingsSection title={t('core.onboarding.settings.title')} description={t('core.onboarding.settings.description')}>
  {#if !groups.length}
    <p class="text-sm text-muted-foreground">{t('core.onboarding.settings.none')}</p>
  {:else}
    <div class="space-y-4">
      <ul class="divide-y">
        {#each groups as group (group.module)}
          <li class="flex items-center gap-2 py-2">
            <span class="min-w-0 flex-1 truncate text-sm font-medium">{group.label}</span>
            <span class="text-sm text-muted-foreground tabular-nums">
              {group.done === group.total ? t('core.onboarding.all.done') : t('core.onboarding.launcher.count', { done: group.done, total: group.total })}
            </span>
            <Button variant="outline" size="sm" disabled={busy} onclick={() => restart(group.module)}>
              {t('core.onboarding.settings.restart')}
            </Button>
          </li>
        {/each}
      </ul>
      <div class="flex gap-2">
        <Button variant="ghost" disabled={busy} onclick={() => restart()}>{t('core.onboarding.settings.restartAll')}</Button>
      </div>
    </div>
  {/if}
</SettingsSection>

{#if $currentUser?.is_staff && allModules.length}
  <SettingsSection title={t('core.onboarding.settings.team')} description={t('core.onboarding.settings.team.description')}>
    <ul class="divide-y">
      {#each allModules as entry (entry.module)}
        <li class="flex items-center gap-2 py-2">
          <label for="onboarding-{entry.module}" class="min-w-0 flex-1 truncate text-sm font-medium">{entry.label}</label>
          {#if team[entry.module]}
            <Hint text={t('core.onboarding.settings.team.hint', { members: team[entry.module].members })}>
              <span class="text-sm text-muted-foreground tabular-nums">
                {t('core.onboarding.settings.team.percent', { percent: team[entry.module].percent })}
              </span>
            </Hint>
          {/if}
          {#if sampleState(entry.module) === 'created'}
            <Hint text={t('core.onboarding.samples.present', { count: samples.data?.created[entry.module]?.count ?? 0 })}>
              <Button variant="ghost" size="sm" class="text-destructive" disabled={busy}
                      onclick={() => removeSamples(entry.module, entry.label)}>
                {t('core.onboarding.samples.remove')}
              </Button>
            </Hint>
          {/if}
          <Switch
            id="onboarding-{entry.module}"
            checked={!isOff(entry.module)}
            disabled={busy || !onboarding.data}
            onCheckedChange={(enabled) => toggle(entry.module, enabled)}
          />
        </li>
      {/each}
    </ul>
  </SettingsSection>
{/if}
</div>
