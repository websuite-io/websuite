<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Plus } from '@lucide/svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import NewRequestSheet from '../components/NewRequestSheet.svelte';
  import PortalSection from '../components/PortalSection.svelte';
  import TicketList from '../components/TicketList.svelte';
  import UnreadBadge from '../components/UnreadBadge.svelte';
  import { loadTickets } from '../lib/api';
  import { canWrite } from '../lib/access.svelte';
  import type { PortalTicket } from '../types';

  /**
   * Die Startseite eines Kunden: von jedem Bereich, was gerade zählt - laufende Leistungen nach
   * Projekten, offene Rechnungen (beides von Erweiterungen) und offene Anliegen, je höchstens `LIMIT`. Alles andere
   * steht auf der Seite des Bereichs, „Alle anzeigen“ führt hin (gewünscht am 25.10.2026).
   */

  /** So viele zeigt die Übersicht je Bereich; Erweiterungen bekommen die Zahl als `limit`. */
  const LIMIT = 3;

  let tickets = $state<PortalTicket[]>([]);
  let loading = $state(true);
  let failed = $state('');
  let creating = $state(false);
  /** Nur lesen (Kundenansicht des Teams oder Zugang „nur lesen“, 0.5) - kein neues Anliegen. */
  const preview = $derived(!canWrite());
  const unread = $derived(tickets.filter((ticket) => ticket.unread).length);
  /** Nur offene (alles außer erledigt), Ungelesene zuerst - erledigte stehen unter „Anliegen“. */
  const open = $derived(tickets.filter((ticket) => ticket.status !== 'done'));
  const first = $derived([...open].sort((a, b) => Number(!!b.unread) - Number(!!a.unread)).slice(0, LIMIT));

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      tickets = await loadTickets();
    } catch (e) {
      failed = (e as Error).message;
    } finally {
      loading = false;
    }
  });
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.portal.overview')}</h1>
      {#if !preview}<Button onclick={() => (creating = true)}><Plus size={16} class="mr-1" />{t('kundenportal.portal.new')}</Button>{/if}
    </div>

    {#if loading}
      <div class="space-y-2"><Skeleton class="h-16 w-full" /><Skeleton class="h-16 w-full" /></div>
    {:else if failed}
      <p class="text-sm text-destructive">{t('kundenportal.portal.notLoaded', { error: failed })}</p>
    {:else}
      <!-- Was Erweiterungen zeigen, etwa Leistungen und Rechnungen - je die ersten `limit`. -->
      <Contributions name="kundenportal.portal.top" props={{ limit: LIMIT }} />
      <PortalSection title={t('kundenportal.portal.requests')} href={tickets.length > first.length ? '/kundenportal/anliegen' : undefined}>
        {#snippet aside()}<UnreadBadge count={unread} />{/snippet}
        <TicketList tickets={first} numbers={false} />
      </PortalSection>
    {/if}
  </div>
</PageShell>

{#if !preview}<NewRequestSheet bind:open={creating} />{/if}
