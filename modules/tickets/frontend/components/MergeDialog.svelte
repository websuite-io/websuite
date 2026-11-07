<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { toast } from 'svelte-sonner';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { mergeTickets, previewMerge, searchTickets, type MergePreview } from '../lib/api';
  import type { Ticket } from '../types';

  /**
   * Ein doppeltes Ticket in ein anderes zusammenführen (Ticket 0.6): Ziel suchen, Vorschau lesen
   * (`/api/tickets/merge/preview`), bestätigen. Rückgängig gibt es nicht; die alte Nummer führt zum Ziel.
   */
  let { open = $bindable(false), ticket, onmerged }: { open?: boolean; ticket: Ticket; onmerged: (targetId: string) => void } = $props();

  let query = $state('');
  let results = $state<Ticket[]>([]);
  let target = $state<Ticket | null>(null);
  let preview = $state<MergePreview | null>(null);
  let error = $state('');
  let confirmPortal = $state(false);
  let confirmLoss = $state(false);
  let busy = $state(false);

  $effect(() => {
    if (!open) return;
    query = '';
    target = null;
    preview = null;
    error = '';
    confirmPortal = false;
    confirmLoss = false;
  });

  let timer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    const text = query;
    if (!open || target) return;
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const found = await searchTickets(text, ticket.id).catch(() => []);
      // Nur Tickets derselben Organisation (oder ohne) - andere hält der Server ohnehin an.
      results = found.filter((r) => !r.organization_id || !ticket.organization_id || r.organization_id === ticket.organization_id);
    }, 250);
    return () => clearTimeout(timer);
  });

  async function choose(row: Ticket) {
    target = row;
    error = '';
    try {
      preview = await previewMerge(ticket.id, row.id);
    } catch (e) {
      preview = null;
      error = (e as Error).message;
    }
  }

  let ready = $derived(
    !!preview && !preview.blocked.length && (!preview.portal || confirmPortal) && (!preview.lost.length || confirmLoss)
  );

  async function merge() {
    if (!target || !ready) return;
    busy = true;
    try {
      const done = await mergeTickets(ticket.id, target.id, { portal: confirmPortal, loss: confirmLoss });
      toast.success(t('tickets.merge.done', { from: formatNumber(ticket.display_id), to: formatNumber(done.number) }));
      open = false;
      onmerged(done.target);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent
    class="sm:max-w-lg"
    onOpenAutoFocus={(event: Event) => {
      // Gleich ins Suchfeld - nicht auf den Hinweis, dessen Tooltip sonst den Titel verdeckt.
      event.preventDefault();
      document.getElementById('merge-search')?.focus();
    }}
  >
    <DialogHeader>
      <DialogTitle>{t('tickets.merge.title', { number: formatNumber(ticket.display_id) })}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      {#if !target}
        <div class="space-y-1.5">
          <Label for="merge-search" class="inline-flex items-center gap-1.5">{t('tickets.merge.into')}<InfoHint text={t('tickets.merge.hint')} /></Label>
          <Input id="merge-search" bind:value={query} placeholder={t('tickets.search')} />
        </div>
        {#if results.length}
          <ul class="max-h-64 space-y-1 overflow-y-auto">
            {#each results as row (row.id)}
              <li>
                <button type="button" class="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent" onclick={() => choose(row)}>
                  {row.title}
                  <span class="flex gap-2 text-xs text-muted-foreground">{#if row.organization_name}<span>{row.organization_name}</span>{/if}<RecordNumber value={row.display_id} copy={false} /></span>
                </button>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="text-sm text-muted-foreground">{t('tickets.merge.noResults')}</p>
        {/if}
      {:else}
        <div class="rounded-md border bg-muted/40 p-3 text-sm">
          <p><span class="font-medium">{ticket.title}</span> <RecordNumber value={ticket.display_id} /> → <span class="font-medium">{target.title}</span> <RecordNumber value={target.display_id} /></p>
          {#if preview}
            <p class="mt-1 text-muted-foreground">
              {t('tickets.merge.moves', { events: preview.moves.events ?? 0, attachments: preview.moves.attachments ?? 0, mails: preview.moves.mails ?? 0 })}
            </p>
          {/if}
        </div>
        {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
        {#if preview?.blocked.length}
          <ul class="space-y-1 text-sm text-destructive">
            {#each preview.blocked as reason (reason)}<li>{reason}</li>{/each}
          </ul>
        {/if}
        {#if preview?.lost.length}
          <div class="flex items-center justify-between gap-2">
            <Label for="merge-loss">{t('tickets.merge.lostFields')}</Label>
            <Switch id="merge-loss" bind:checked={confirmLoss} />
          </div>
        {/if}
        {#if preview?.portal}
          <div class="flex items-center justify-between gap-2">
            <Label for="merge-portal" class="inline-flex items-center gap-1.5">{t('tickets.merge.portal')}<InfoHint text={t('tickets.merge.portalHint')} /></Label>
            <Switch id="merge-portal" bind:checked={confirmPortal} />
          </div>
        {/if}
      {/if}
    </div>
    <DialogFooter class="gap-2">
      {#if target}
        <Button variant="outline" onclick={() => ((target = null), (preview = null))}>{t('tickets.merge.other')}</Button>
      {/if}
      <Button variant="destructive" disabled={!ready || busy} onclick={merge}>{t('tickets.merge.confirm')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
