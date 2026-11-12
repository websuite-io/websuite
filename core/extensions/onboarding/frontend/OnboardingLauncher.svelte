<script lang="ts">
  import { onMount } from 'svelte';
  import { afterNavigate, goto } from '$app/navigation';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { ListChecks } from '@lucide/svelte';
  import { onServerSignal } from '#core/api/http.ts';
  import { startPractice, stopPractice } from '#core/api/practice.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { Button } from '#design/ui/button/index.ts';
  import * as Sheet from '#design/ui/sheet/index.ts';
  import Hint from '#design/Hint.svelte';
  import InfoHint from '#design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { stepsFor, type RegisteredOnboardingStep } from '#core/shell/onboarding.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import {
    addSamples,
    dropSamples,
    isOff,
    isOpen,
    mark,
    onboarding,
    refresh,
    refreshSamples,
    samples,
    sampleState,
    stateOf
  } from './progress.svelte';

  /**
   * „Erste Schritte“ unten rechts - die Checkliste des Moduls, in dem man gerade ist, nur mit den Schritten,
   * die die eigenen Rechte erlauben. „Später“ blendet sie für diese Sitzung aus; beim nächsten Anmelden kommt
   * sie wieder, bis alles erledigt oder übersprungen ist.
   */
  const LATER = 'core.onboarding.later';
  /** Die Meldung nach dem Neuladen (Beispieldaten) - die Seiten der Module laden ihre Listen selbst. */
  const AFTER_RELOAD = 'core.onboarding.toast';

  function reloadWith(message: string) {
    try {
      sessionStorage.setItem(AFTER_RELOAD, message);
    } catch {
      toast.success(message);
    }
    location.reload();
  }

  let later = $state<string[]>([]);

  const module = $derived(modules.active(page.url.pathname)?.id.split('.')[0] ?? '');
  const steps = $derived(
    module ? stepsFor(modules.onboardingSteps.filter((s) => s.module === module), $currentUser) : []
  );
  const done = $derived(steps.filter((s) => !isOpen(s.id)).length);
  const visible = $derived(
    steps.length > 0 && onboarding.data !== null && done < steps.length && !later.includes(module) && !isOff(module)
  );
  const moduleLabel = $derived(t(modules.find(module)?.label ?? module));

  /** Was schon erledigt war - neu Erledigtes bekommt einen Toast. */
  let known: Set<string> | null = null;
  function noteDone() {
    const now = new Set(modules.onboardingSteps.filter((s) => stateOf(s.id) === 'done').map((s) => s.id));
    if (known) {
      for (const step of modules.onboardingSteps) {
        if (now.has(step.id) && !known.has(step.id)) toast.success(t('core.onboarding.done.toast', { step: t(step.title) }));
      }
    }
    known = now;
  }

  async function reload() {
    await refresh();
    noteDone();
    if ($currentUser?.is_staff) void refreshSamples();
  }

  /** Beispieldaten des Moduls (nur Administratoren): anlegen oder genau diese wieder entfernen. */
  let sampleBusy = $state(false);
  const sample = $derived($currentUser?.is_staff ? sampleState(module) : null);

  async function createSample() {
    sampleBusy = true;
    try {
      const count = await addSamples(module);
      reloadWith(t('core.onboarding.samples.created', { count }));
    } catch (e) {
      toast.error(t('core.onboarding.failed', { error: e instanceof Error ? e.message : String(e) }));
    } finally {
      sampleBusy = false;
    }
  }

  async function removeSample() {
    // Erst die Checkliste schliessen: die Rueckfrage liegt sonst hinter dem modalen Seitenblatt und nimmt keinen Klick an.
    onboarding.open = false;
    const ok = await confirmAction({
      title: t('core.onboarding.samples.remove.title', { module: moduleLabel }),
      description: t('core.onboarding.samples.remove.text'),
      confirmLabel: t('core.onboarding.samples.remove'),
      destructive: true
    });
    if (!ok) return;
    sampleBusy = true;
    try {
      await dropSamples(module);
      reloadWith(t('core.onboarding.samples.removed'));
    } catch (e) {
      toast.error(t('core.onboarding.failed', { error: e instanceof Error ? e.message : String(e) }));
    } finally {
      sampleBusy = false;
    }
  }

  onMount(() => {
    try {
      later = JSON.parse(sessionStorage.getItem(LATER) ?? '[]');
      const message = sessionStorage.getItem(AFTER_RELOAD);
      sessionStorage.removeItem(AFTER_RELOAD);
      if (message) toast.success(message);
    } catch {
      later = [];
    }
    void reload();
    const stop = onServerSignal((signal) => {
      // Der Übungsmodus läuft weiter, bis man ihn beendet: eine Seite schickt oft mehrere Anfragen (erst die
      // Prüfung auf Dubletten, dann das Anlegen) - endete er nach der ersten, würde die zweite echt.
      if (signal.kind !== 'practiced' || !signal.step || practisedNow.has(signal.step)) return;
      practisedNow.add(signal.step);
      toast.success(t('core.onboarding.practiced.toast'));
      // Geübt merkt sich der Fortschritt selbst - Erledigtes bleibt erledigt (Server).
      void mark(signal.step, 'practiced').then(noteDone, () => {});
    });
    const onFocus = () => void reload();
    window.addEventListener('focus', onFocus);
    return () => {
      stop();
      window.removeEventListener('focus', onFocus);
    };
  });
  afterNavigate(() => void reload());

  /** Schritte, die in diesem Übungslauf schon gemeldet sind - ein Toast je Lauf. */
  const practisedNow = new Set<string>();

  function go(step: RegisteredOnboardingStep, practise = false) {
    if (practise) {
      practisedNow.delete(step.id);
      startPractice(step.id);
    } else {
      stopPractice();
    }
    onboarding.open = false;
    void goto(step.href).then(() => step.target && highlight(step.target));
  }

  /**
   * Die Stelle zeigen, an der es weitergeht (`data-onboarding` an einem Element der Seite): in den Blick holen und
   * ein paar Sekunden umranden. Die Seite lädt vielleicht noch - darum kurz weiter suchen.
   */
  function highlight(target: string, tries = 20) {
    const element = document.querySelector<HTMLElement>(`[data-onboarding="${CSS.escape(target)}"]`);
    if (!element) {
      if (tries > 0) setTimeout(() => highlight(target, tries - 1), 150);
      return;
    }
    element.scrollIntoView({ block: 'center', behavior: 'smooth' });
    element.setAttribute('data-onboarding-active', '');
    setTimeout(() => element.removeAttribute('data-onboarding-active'), 4000);
  }

  async function check(step: RegisteredOnboardingStep, state: 'done' | 'skipped') {
    try {
      await mark(step.id, state);
      noteDone();
    } catch (e) {
      toast.error(t('core.onboarding.failed', { error: e instanceof Error ? e.message : String(e) }));
    }
  }

  function postpone() {
    later = [...later, module];
    try {
      sessionStorage.setItem(LATER, JSON.stringify(later));
    } catch {
      /* ohne Speicher gilt „später“ nur bis zum Neuladen */
    }
    onboarding.open = false;
  }

  const dot = (id: string) => {
    const state = stateOf(id);
    return state === 'done' ? 'bg-success' : state === 'practiced' ? 'bg-primary' : state === 'skipped' ? 'bg-muted-foreground/40' : 'border border-muted-foreground/60';
  };
  const stateText = (id: string) => t(`core.onboarding.state.${stateOf(id) ?? 'open'}`);
</script>

<style>
  /* Die hervorgehobene Stelle - Farbe nur über Tokens; ohne Bewegung, wenn das System sie abgeschaltet hat. */
  :global([data-onboarding-active]) {
    outline: 2px solid var(--primary);
    outline-offset: 3px;
    animation: onboarding-pulse 1.2s ease-in-out 3;
  }
  @keyframes -global-onboarding-pulse {
    50% {
      outline-offset: 6px;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    :global([data-onboarding-active]) {
      animation: none;
    }
  }
</style>

{#if visible}
  <Button variant="outline" class="rounded-full shadow-md" onclick={() => (onboarding.open = true)} aria-label={t('core.onboarding.launcher')}>
    <ListChecks class="size-4" aria-hidden="true" />
    <span class="hidden sm:inline">{t('core.onboarding.launcher')}</span>
    <span class="text-muted-foreground tabular-nums">{t('core.onboarding.launcher.count', { done, total: steps.length })}</span>
  </Button>
{/if}

<Sheet.Root bind:open={onboarding.open}>
  <Sheet.Content class="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{t('core.onboarding.title', { module: moduleLabel })}</Sheet.Title>
    </Sheet.Header>
    <ul class="space-y-2 px-4">
      {#each steps as step (step.id)}
        <li class="flex flex-wrap items-center gap-2 rounded-md border bg-muted/40 p-3">
          <Hint text={stateText(step.id)}>
            <span class="inline-block size-2.5 shrink-0 rounded-full {dot(step.id)}" role="img" aria-label={stateText(step.id)}></span>
          </Hint>
          <span class="min-w-0 flex-1 text-sm font-medium" class:line-through={stateOf(step.id) === 'done'}>
            {t(step.title)}
          </span>
          {#if step.hint}<InfoHint text={t(step.hint)} />{/if}
          {#if isOpen(step.id)}
            <div class="flex w-full justify-end gap-2">
              {#if step.manual}
                <Button variant="outline" size="sm" onclick={() => check(step, 'done')}>{t('core.onboarding.check')}</Button>
              {:else}
                {#if step.practice}
                  <Hint text={t('core.onboarding.practice.hint')}>
                    <Button variant="ghost" size="sm" onclick={() => go(step, true)}>{t('core.onboarding.practice')}</Button>
                  </Hint>
                {/if}
                <Button variant="outline" size="sm" onclick={() => go(step)}>{t('core.onboarding.go')}</Button>
              {/if}
              <Button variant="ghost" size="sm" class="text-muted-foreground" onclick={() => check(step, 'skipped')}>
                {t('core.onboarding.skip')}
              </Button>
            </div>
          {/if}
        </li>
      {/each}
    </ul>
    {#if sample}
      <div class="mx-4 flex flex-wrap items-center gap-2 rounded-md border border-dashed bg-card p-3" class:justify-end={sample !== 'created'}>
        {#if sample === 'created'}
          <span class="min-w-0 flex-1 text-sm text-muted-foreground">
            {t('core.onboarding.samples.present', { count: samples.data?.created[module]?.count ?? 0 })}
          </span>
          <Button variant="ghost" size="sm" class="text-destructive" disabled={sampleBusy} onclick={removeSample}>
            {t('core.onboarding.samples.remove')}
          </Button>
        {:else}
          <InfoHint text={t('core.onboarding.samples.hint')} />
          <Button variant="outline" size="sm" disabled={sampleBusy} onclick={createSample}>
            {t('core.onboarding.samples.create')}
          </Button>
        {/if}
      </div>
    {/if}
    <Sheet.Footer>
      <Button variant="ghost" onclick={postpone}>{t('core.onboarding.later')}</Button>
    </Sheet.Footer>
  </Sheet.Content>
</Sheet.Root>
