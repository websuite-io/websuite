<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { canWrite } from '#modules/kundenportal/public/index.ts';
  import { loadPortalRating, ratePortal, type PortalState } from './api';
  import RatingForm from './RatingForm.svelte';
  import Stars from './Stars.svelte';

  /** Im Portal am erledigten Anliegen (Platz `kundenportal.ticket`): bewerten oder die eigene Bewertung lesen. */
  let { ticketId }: { ticketId: string; status?: string } = $props();

  let found = $state<PortalState | null>(null);

  $effect(() => {
    void loadPortalRating(ticketId).then((s) => (found = s)).catch(() => (found = null));
  });

  async function send(score: number, comment: string) {
    try {
      found = await ratePortal(ticketId, score, comment);
      toast.success(t('tickets.zufriedenheit.thanks'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

{#if found?.state === 'open' && canWrite()}
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h2 class="text-sm font-medium">{t('tickets.zufriedenheit.title')}</h2>
    <RatingForm id="portal-rating" onsubmit={send} />
  </section>
{:else if found?.state === 'rated'}
  <section class="space-y-2 rounded-lg border bg-card p-4 sm:p-5">
    <h2 class="text-sm font-medium">{t('tickets.zufriedenheit.yours')}</h2>
    <Stars value={found.score ?? 0} readonly />
    {#if found.comment}<p class="whitespace-pre-line text-sm text-muted-foreground">{found.comment}</p>{/if}
  </section>
{/if}
