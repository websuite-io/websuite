<script lang="ts">
  import { Mail } from '@lucide/svelte';
  import { apiFetch, readJson } from '#core/api/http.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Am Ticket aus einer Mail: an wen Antworten gehen, und als Punkt, wie die letzte ging. */
  interface Status {
    mail: boolean;
    to?: string;
    last?: { state: 'pending' | 'sent' | 'failed' | 'refused'; error: string; at: string } | null;
  }

  let { ticketId }: { ticketId: string } = $props();
  let status = $state<Status | null>(null);

  $effect(() => {
    const id = ticketId;
    apiFetch(`/api/tickets/mail/tickets/${id}`)
      .then(async (response) => (status = response.ok ? await readJson<Status>(response) : null))
      .catch(() => (status = null));
  });

  let dot = $derived.by(() => {
    const last = status?.last;
    if (!last) return null;
    const color = last.state === 'sent' ? 'bg-success' : last.state === 'pending' ? 'bg-warning' : 'bg-destructive';
    return { color, text: t(`tickets.mail.state.${last.state}`, { error: last.error }) };
  });
</script>

{#if status?.mail}
  <p class="flex items-center gap-2 text-xs text-muted-foreground">
    <Mail size={14} class="shrink-0" />
    <span class="min-w-0 break-words">{t('tickets.mail.hint', { to: status.to ?? '' })}</span>
    {#if dot}
      <Hint text={dot.text}><span class="inline-block size-2 shrink-0 rounded-full {dot.color}" role="img" aria-label={dot.text}></span></Hint>
    {/if}
  </p>
{/if}
