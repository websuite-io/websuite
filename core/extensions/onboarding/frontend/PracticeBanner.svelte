<script lang="ts">
  import { FlaskConical } from '@lucide/svelte';
  import { goto } from '$app/navigation';
  import { practice, stopPractice } from '#core/api/practice.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { onboarding } from './progress.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import InfoHint from '#design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Solange geübt wird: ein Streifen über dem Inhalt, damit niemand meint, er arbeite echt. „Beenden“ führt
   * zurück zur Seite des Schritts und öffnet die Checkliste - was eben „angelegt“ wurde, gibt es ja nicht.
   */
  async function stop() {
    const step = modules.onboardingSteps.find((s) => s.id === practice.step);
    stopPractice();
    if (step) {
      await goto(step.href);
      onboarding.open = true;
    }
  }
</script>

{#if practice.active}
  <div
    class="safe-area-x sticky top-12 z-40 flex items-center gap-2 border-b bg-warning-subtle py-2 text-sm text-warning-subtle-foreground [--safe-min:1rem]"
    role="status"
    aria-live="polite"
  >
    <FlaskConical class="size-4 shrink-0" aria-hidden="true" />
    <span class="min-w-0 flex-1 font-medium">{t('core.onboarding.banner')}</span>
    <InfoHint text={t('core.onboarding.banner.hint')} />
    <Button variant="outline" size="sm" onclick={stop}>{t('core.onboarding.banner.stop')}</Button>
  </div>
{/if}
