<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Sparkles } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Markdown } from '#modules/ki/public/index.ts';
  import type { RunFeedbackProps } from '#modules/scripts/public/index.ts';
  import { askCoach, loadStatus, wasSpoken } from './api';

  /**
   * Der Knopf „Rückmeldung vom Coach“ unter der Auswertung eines gesprochenen Durchgangs (Platz
   * `scripts.run.feedback`). Erscheint nur, wenn der Coach für dieses Konto geht (Recht, KI
   * eingerichtet). An den Server geht der Wortvergleich, nie der Ton.
   */
  let props: RunFeedbackProps = $props();

  let available = $state(false);
  let remaining = $state(0);
  let busy = $state(false);
  let answer = $state('');

  onMount(async () => {
    try {
      const status = await loadStatus();
      available = Boolean(status?.ready);
      remaining = status?.remaining ?? 0;
    } catch {
      available = false;
    }
  });

  async function ask() {
    busy = true;
    try {
      const result = await askCoach(props);
      answer = result.feedback;
      remaining = result.remaining;
    } catch (e) {
      toast.error(t('scripts.coach.failed'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      busy = false;
    }
  }
</script>

{#if available && wasSpoken(props)}
  <div class="space-y-3 rounded-md border bg-muted/40 p-3">
    <div class="flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" onclick={ask} disabled={busy || remaining <= 0}>
        <Sparkles size={14} />{busy ? t('scripts.coach.asking') : answer ? t('scripts.coach.again') : t('scripts.coach.ask')}
      </Button>
      <InfoHint text={t('scripts.coach.hint')} />
      <span class="text-xs tabular-nums text-muted-foreground">{t('scripts.coach.remaining', { count: remaining })}</span>
    </div>
    {#if answer}
      <div class="text-sm" aria-live="polite">
        <Markdown content={answer} linkFilter={() => undefined} />
      </div>
    {/if}
  </div>
{/if}
