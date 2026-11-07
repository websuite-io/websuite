<!-- Die Anliegen als Liste - auf der Übersicht (die ersten) und auf der Seite „Anliegen“ (alle). -->
<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { ChevronRight } from '@lucide/svelte';
  import StatusBadge from './StatusBadge.svelte';
  import type { PortalTicket } from '../types';

  /** `numbers`: die Nummer klein hinter dem Datum - auf der Übersicht ohne, dort zählt nur, worum es geht. */
  let { tickets, numbers = true }: { tickets: PortalTicket[]; numbers?: boolean } = $props();
</script>

{#if tickets.length === 0}
  <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kundenportal.portal.empty')}</div>
{:else}
  <ul class="divide-y overflow-hidden rounded-lg border bg-card">
    {#each tickets as ticket (ticket.id)}
      <li>
        <a href="/kundenportal/ticket/{ticket.id}" class="flex items-center gap-3 p-4 transition-colors hover:bg-muted/40">
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-2 font-medium">
              {#if ticket.unread}
                <Hint text={t('kundenportal.portal.unread')}>
                  <span class="size-2 shrink-0 rounded-full bg-primary" role="img" aria-label={t('kundenportal.portal.unread')}></span>
                </Hint>
              {/if}
              <!-- Am Handy zwei Zeilen statt abgeschnitten, der Status steht dann darunter. -->
              <span class="line-clamp-2 sm:truncate">{ticket.title}</span>
            </div>
            <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span class="sm:hidden"><StatusBadge status={ticket.status} /></span>
              {t('kundenportal.portal.updated', { date: new Date(ticket.updated_at).toLocaleDateString(language.locale) })}{#if numbers && ticket.number}<span class="-ml-1">–</span><RecordNumber value={ticket.number} copy={false} />{/if}
            </div>
          </div>
          <span class="hidden sm:inline-flex"><StatusBadge status={ticket.status} /></span>
          <ChevronRight size={16} class="shrink-0 text-muted-foreground" />
        </a>
      </li>
    {/each}
  </ul>
{/if}
