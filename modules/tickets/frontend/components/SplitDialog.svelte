<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { toast } from 'svelte-sonner';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { previewSplit, splitTicket, type SplitPreview } from '../lib/api';
  import type { Ticket, TicketEvent } from '../types';

  /**
   * Ein Ticket aufteilen (Ticket 0.7): Kommentare wählen, Betreff des neuen Tickets, Vorschau
   * (`/api/tickets/split/preview`), aufteilen. Die Kommentare ziehen mit ihren Anhängen ins neue Ticket;
   * in beiden steht ein Verweis auf das andere.
   */
  let {
    open = $bindable(false),
    ticket,
    events,
    onsplit
  }: { open?: boolean; ticket: Ticket; events: TicketEvent[]; onsplit: (targetId: string) => void } = $props();

  let comments = $derived(events.filter((e) => e.kind === 'comment'));
  let chosen = $state<Set<string>>(new Set());
  let title = $state('');
  let preview = $state<SplitPreview | null>(null);
  let error = $state('');
  let busy = $state(false);

  $effect(() => {
    if (!open) return;
    chosen = new Set();
    title = ticket.title;
    preview = null;
    error = '';
  });

  function toggle(id: string, on: boolean) {
    const next = new Set(chosen);
    if (on) next.add(id);
    else next.delete(id);
    chosen = next;
  }

  let timer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    const ids = [...chosen];
    if (!open) return;
    clearTimeout(timer);
    if (!ids.length) {
      preview = null;
      return;
    }
    timer = setTimeout(async () => {
      try {
        preview = await previewSplit(ticket.id, ids);
        error = '';
      } catch (e) {
        preview = null;
        error = (e as Error).message;
      }
    }, 200);
    return () => clearTimeout(timer);
  });

  let ready = $derived(!!preview && !preview.blocked.length && chosen.size > 0 && !!title.trim());

  async function split() {
    if (!ready) return;
    busy = true;
    try {
      const done = await splitTicket(ticket.id, [...chosen], title.trim());
      toast.success(t('tickets.split.done', { number: formatNumber(done.number), count: done.moved.events }));
      open = false;
      onsplit(done.target);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  const when = (iso: string) => new Date(iso).toLocaleString(language.locale, { dateStyle: 'short', timeStyle: 'short' });
</script>

<Dialog bind:open>
  <DialogContent class="max-h-[90vh] overflow-y-auto sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{t('tickets.split.title', { number: formatNumber(ticket.display_id) })}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label for="split-title">{t('tickets.split.newTitle')}</Label>
        <Input id="split-title" bind:value={title} maxlength={300} />
      </div>
      <div class="space-y-1.5">
        <p class="inline-flex items-center gap-1.5 text-sm font-medium">{t('tickets.split.choose')}<InfoHint text={t('tickets.split.hint')} /></p>
        {#if comments.length}
          <ul class="max-h-72 space-y-2 overflow-y-auto">
            {#each comments as event (event.id)}
              <li class="flex items-start gap-2 rounded-md border p-2 {event.public ? 'border-primary/30 bg-primary/5' : 'bg-muted/40'}">
                <Checkbox
                  id="split-{event.id}"
                  checked={chosen.has(event.id)}
                  onCheckedChange={(on: boolean) => toggle(event.id, on)}
                  class="mt-0.5"
                />
                <label for="split-{event.id}" class="min-w-0 flex-1 text-sm">
                  <span class="block text-xs text-muted-foreground">
                    {when(event.created_at)} · {event.from_customer ? t('tickets.history.fromCustomer') : event.public ? t('tickets.history.toCustomer') : t('tickets.split.internal')}
                  </span>
                  <span class="line-clamp-2 whitespace-pre-line">{event.body}</span>
                </label>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="text-sm text-muted-foreground">{t('tickets.split.noComments')}</p>
        {/if}
      </div>
      {#if preview}
        <div class="rounded-md border bg-muted/40 p-3 text-sm">
          {t('tickets.split.moves', { events: preview.moves.events, attachments: preview.moves.attachments })}
          {#if preview.portal}<span class="block text-muted-foreground">{t('tickets.split.portal')}</span>{/if}
        </div>
      {/if}
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      {#if preview?.blocked.length}
        <ul class="space-y-1 text-sm text-destructive">
          {#each preview.blocked as reason (reason)}<li>{reason}</li>{/each}
        </ul>
      {/if}
    </div>
    <DialogFooter class="gap-2">
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button disabled={!ready || busy} onclick={split}>{t('tickets.split.confirm')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
