<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { acceptLicense } from '#core/api/license.ts';
  import { saveSettings } from '#core/api/account.ts';
  import { LOCALES, language, t, type Locale } from '#core/i18n/i18n.svelte.ts';
  import LicenseSummary from '#core/platform/license/LicenseSummary.svelte';
  import LicenseDialog from '#core/platform/license/LicenseDialog.svelte';
  import EditionSetupStep from '#core/platform/EditionSetupStep.svelte';
  import { licenseGate } from '#core/platform/license/licenseGate.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import type { RegisteredSetupStep } from '#core/shell/setupSteps.ts';
  import { Check, LoaderCircle } from '@lucide/svelte';

  /**
   * Die Einrichtung beim ersten Start - Sprache, Lizenz, Edition, fertig.
   *
   * Erst nach der Zustimmung lässt die Hülle die App benutzen
   * (`licenseGate` in `Shell.svelte`). Zustimmen kann nur ein Administrator;
   * wer keiner ist, sieht in der Hülle „wird noch eingerichtet" und kommt gar
   * nicht hierher. Nach der Lizenz fragt der Core nach einem freiwilligen Business-Schlüssel
   * (`EditionSetupStep`, Plan `docs/roadmap/v1-3/editionen.md`); dann kommen die Schritte der Module
   * (`setupSteps` in `register()`), etwa libreworkspace: mit oder ohne.
   */

  /**
   * Die Schritte der Module, festgehalten beim Verlassen der Lizenz. Ein Schritt
   * darf sein eigenes Modul abschalten („ohne Libre Workspace") - die Registry
   * liesse ihn dann verschwinden, während er noch auf dem Schirm ist.
   */
  let moduleSteps = $state<RegisteredSetupStep[]>(modules.setupSteps);
  const steps = $derived(['language', 'license', 'edition', ...moduleSteps.map((s) => s.id), 'done']);
  let step = $state('language');
  const current = $derived(moduleSteps.find((s) => s.id === step));
  let agreed = $state(false);
  let busy = $state(false);
  let dialogOpen = $state(false);

  const index = $derived(steps.indexOf(step));

  function next() {
    step = steps[Math.min(index + 1, steps.length - 1)];
  }

  function back() {
    // Zurück vor die Lizenz geht nicht mehr - sie ist bestätigt.
    step = steps[Math.max(index - 1, 2)] ?? step;
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    await licenseGate.refresh();
    // Schon bestätigt (etwa ein zweiter Tab): hier gibt es nichts mehr zu tun.
    if (licenseGate.status?.accepted) step = 'done';
  });

  function chooseLanguage(next: Locale) {
    language.set(next);
    language.persist(next);
  }

  async function continueFromLanguage() {
    // Ans Konto, damit sie auf jedem Gerät gilt - scheitert es, gilt sie hier trotzdem.
    void saveSettings({ platform: { language: language.locale } });
    step = 'license';
  }

  async function accept() {
    busy = true;
    try {
      licenseGate.set(await acceptLicense());
      moduleSteps = modules.setupSteps;
      next();
    } catch (e) {
      toast.error(t('setup.license.failed'), {
        description: e instanceof Error ? e.message : String(e)
      });
    } finally {
      busy = false;
    }
  }
</script>

<PageShell width="md">
  <div class="space-y-8">
    <div class="space-y-1.5">
      <p class="text-sm text-muted-foreground">
        {t('setup.title')} · {t('setup.step', { current: index + 1, total: steps.length })}
      </p>
      <!-- Der Fortschritt als Balken, ein Teil je Schritt. -->
      <div class="flex gap-1.5" aria-hidden="true">
        {#each steps as s, i (s)}
          <div class="h-1 flex-1 rounded-full {i <= index ? 'bg-primary' : 'bg-border'}"></div>
        {/each}
      </div>
    </div>

    {#if step === 'language'}
      <section class="space-y-4">
        <h1 class="text-2xl font-bold tracking-tight">{t('setup.language.title')}</h1>
        <p class="text-sm text-muted-foreground">{t('setup.language.text')}</p>
        <div class="flex flex-wrap gap-2" role="radiogroup" aria-label={t('language.title')}>
          {#each LOCALES as option (option.id)}
            {@const chosen = language.locale === option.id}
            <button
              type="button"
              role="radio"
              aria-checked={chosen}
              lang={option.id}
              class="flex items-center gap-2 rounded-full border px-4 py-2 text-sm transition-colors {chosen
                ? 'border-primary bg-primary/10 font-medium'
                : 'border-input hover:bg-accent'}"
              onclick={() => chooseLanguage(option.id)}
            >
              {option.label}
            </button>
          {/each}
        </div>
        <div class="flex justify-end">
          <Button onclick={continueFromLanguage}>{t('common.next')}</Button>
        </div>
      </section>
    {:else if step === 'license'}
      <section class="space-y-4">
        <h1 class="text-2xl font-bold tracking-tight">{t('setup.license.title')}</h1>
        <div class="rounded-lg border bg-card p-4 sm:p-5">
          <LicenseSummary />
        </div>
        <Button variant="outline" onclick={() => (dialogOpen = true)}>{t('license.full.read')}</Button>
        <label class="flex items-start gap-3 rounded-md border bg-muted/40 p-3 text-sm">
          <Checkbox bind:checked={agreed} class="mt-0.5" />
          <span>{t('setup.license.agree')}</span>
        </label>
        <div class="flex justify-between gap-2">
          <Button variant="ghost" onclick={() => (step = 'language')}>{t('common.back')}</Button>
          <Button disabled={!agreed || busy} onclick={accept}>
            {#if busy}<LoaderCircle class="animate-spin" />{/if}
            {t('setup.license.accept')}
          </Button>
        </div>
      </section>
    {:else if step === 'edition'}
      <section class="space-y-4">
        <h1 class="text-2xl font-bold tracking-tight">{t('edition.setup.title')}</h1>
        <EditionSetupStep {next} />
      </section>
    {:else if current}
      <section class="space-y-4">
        <h1 class="text-2xl font-bold tracking-tight">{t(current.title)}</h1>
        {#await current.load() then loaded}
          <loaded.default {next} {back} />
        {/await}
      </section>
    {:else}
      <section class="space-y-4">
        <h1 class="flex items-center gap-2 text-2xl font-bold tracking-tight">
          <Check class="text-primary" />{t('setup.done.title')}
        </h1>
        <p class="text-sm text-muted-foreground">{t('setup.done.text')}</p>
        <div class="flex justify-end">
          <Button onclick={() => goto('/dashboard')}>{t('setup.done.open')}</Button>
        </div>
      </section>
    {/if}
  </div>
</PageShell>

<LicenseDialog bind:open={dialogOpen} />
