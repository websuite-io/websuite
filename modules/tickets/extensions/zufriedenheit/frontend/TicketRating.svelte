<script lang="ts">
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadTicketRating, type Rating } from './api';
  import Stars from './Stars.svelte';

  /** Für das Team am Ticket (Platz `tickets.ticket`): die Bewertung des Kunden - nur lesen. */
  let { ticketId }: { ticketId: string; organizationId?: string | null } = $props();

  let rating = $state<Rating | null>(null);

  $effect(() => {
    void loadTicketRating(ticketId).then((r) => (rating = r)).catch(() => (rating = null));
  });
</script>

{#if rating}
  <div class="space-y-1.5">
    <p class="inline-flex items-center gap-1.5 text-sm font-medium">{t('tickets.zufriedenheit.team')}<InfoHint text={t('tickets.zufriedenheit.teamHint')} /></p>
    {#if rating.rated_at && rating.score}
      <Stars value={rating.score} readonly />
      {#if rating.comment}<p class="whitespace-pre-line text-sm">{rating.comment}</p>{/if}
      <p class="text-xs text-muted-foreground">
        {new Date(rating.rated_at).toLocaleDateString(language.locale)} · {t(`tickets.zufriedenheit.via.${rating.via || 'mail'}`)}
      </p>
    {:else}
      <p class="text-sm text-muted-foreground">{t('tickets.zufriedenheit.asked')}</p>
    {/if}
  </div>
{/if}
