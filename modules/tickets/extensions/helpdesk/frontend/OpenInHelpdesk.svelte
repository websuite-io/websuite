<script lang="ts">
  import { onMount } from 'svelte';
  import { ExternalLink } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { helpdeskLink } from './api';

  /**
   * „Im Helpdesk öffnen“ - am Ticket (`tickets.ticket`, mit `ticketId`) direkt auf das Ticket, über
   * der Liste (`tickets.list.actions`) auf die Liste im Helpdesk. Ist der Helpdesk nicht
   * eingerichtet oder das Ticket nicht dort, bleibt der Platz leer.
   */
  let { ticketId = '' }: { ticketId?: string; organizationId?: string | null } = $props();

  let url = $state('');

  onMount(async () => {
    const link = await helpdeskLink(ticketId).catch(() => null);
    // Nur eine Web-Adresse (`safeWebUrl`) - sie kommt aus einer Einstellung (Ticket 1.0).
    if (link && (link.linked || !ticketId)) url = safeWebUrl(link.url) ?? '';
  });
</script>

{#if url}
  {#if ticketId}
    <Button variant="outline" class="w-full" href={url} target="_blank" rel="noopener">
      <ExternalLink size={16} class="mr-1" />{t('tickets.helpdesk.open')}
    </Button>
  {:else}
    <Hint text={t('tickets.helpdesk.openList')}>
      <Button variant="ghost" size="icon" href={url} target="_blank" rel="noopener" aria-label={t('tickets.helpdesk.openList')}>
        <ExternalLink size={16} />
      </Button>
    </Hint>
  {/if}
{/if}
