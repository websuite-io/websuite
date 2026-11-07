<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import FileAttachments from '#core/design/FileAttachments.svelte';
  import FilePicker from '#core/design/FilePicker.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { ArrowLeft } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import StatusBadge from '../components/StatusBadge.svelte';
  import { cancelTicket, loadTicket, reply, resolveTicket, uploadAttachments } from '../lib/api';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { CheckCheck, XCircle } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { statusKey } from '../lib/status';
  import { canWrite } from '../lib/access.svelte';
  import type { PortalEvent, PortalTicket } from '../types';

  /** Ein Anliegen: Beschreibung, Verlauf (ohne Internes - das liefert der Server gar nicht) und Antworten. */

  let id = $derived(page.params.id ?? '');
  let ticket = $state<(PortalTicket & { history: PortalEvent[] }) | null>(null);
  let loading = $state(true);
  let body = $state('');
  let sending = $state(false);
  let files = $state<File[]>([]);
  /** Nur lesen (Kundenansicht des Teams oder Zugang „nur lesen“, 0.5): kein Erledigt, kein Stornieren, keine Antwort. */
  const preview = $derived(!canWrite());

  $effect(() => {
    if (id) void load(id);
  });

  async function load(ticketId: string) {
    if (!(await requireUser())) return;
    loading = true;
    ticket = await loadTicket(ticketId).catch(() => null);
    loading = false;
  }

  async function send(event: SubmitEvent) {
    event.preventDefault();
    if (!body.trim()) return;
    sending = true;
    try {
      const answer = await reply(id, body);
      body = '';
      if (files.length) {
        try {
          await uploadAttachments(id, files, answer.id);
        } finally {
          files = [];
        }
      }
      toast.success(t('kundenportal.portal.replied'));
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      sending = false;
    }
  }

  /** „Erledigt“ oder „Stornieren“ - das Team bekommt Bescheid, das Anliegen gilt als erledigt. */
  async function close(cancel: boolean) {
    if (!ticket) return;
    const ok = await confirmAction({
      title: t(cancel ? 'kundenportal.portal.cancel.title' : 'kundenportal.portal.resolve.title'),
      description: t(cancel ? 'kundenportal.portal.cancel.description' : 'kundenportal.portal.resolve.description', { title: ticket.title }),
      confirmLabel: t(cancel ? 'kundenportal.portal.cancel.confirm' : 'kundenportal.portal.resolve.confirm'),
      destructive: cancel
    });
    if (!ok) return;
    try {
      await (cancel ? cancelTicket(id) : resolveTicket(id));
      toast.success(t(cancel ? 'kundenportal.portal.cancel.done' : 'kundenportal.portal.resolve.done'));
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const when = (iso: string) => new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });
  const who = (e: PortalEvent) =>
    e.from_customer ? t('kundenportal.portal.you') : e.author || t('kundenportal.portal.team');
</script>

<PageShell>
  {#if loading && !ticket}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !ticket}
    <p class="text-muted-foreground">{t('kundenportal.portal.notFound')} <a href="/kundenportal/anliegen" class="hover:underline">{t('kundenportal.portal.back')}</a></p>
  {:else}
    <div class="space-y-8">
      <div>
        <a href="/kundenportal/anliegen" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
          <ArrowLeft size={14} />{t('kundenportal.portal.back')}
        </a>
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 class="text-2xl font-bold tracking-tight">{ticket.title}</h1>
            <!-- Die Nummer klein neben dem Stand, nicht im Titel. -->
            <div class="mt-1 flex items-center gap-2"><StatusBadge status={ticket.status} /><RecordNumber value={ticket.number} class="text-xs" /></div>
          </div>
          {#if ticket.status !== 'done' && !preview}
            <div class="flex gap-2">
              <Button variant="outline" onclick={() => close(false)}><CheckCheck size={16} class="mr-1" />{t('kundenportal.portal.resolve.button')}</Button>
              <Hint text={t('kundenportal.portal.cancel.button')}>
                <Button variant="ghost" size="icon" onclick={() => close(true)} aria-label={t('kundenportal.portal.cancel.button')}><XCircle size={16} /></Button>
              </Hint>
            </div>
          {/if}
        </div>
      </div>

      <!-- Platz für Erweiterungen am Anliegen, etwa die Bewertung nach „erledigt“ (`tickets.zufriedenheit`). -->
      {#if ticket.status === 'done'}
        <Contributions name="kundenportal.ticket" props={{ ticketId: ticket.id, status: ticket.status }} />
      {/if}

      <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        {#if ticket.description}<p class="whitespace-pre-line text-sm">{ticket.description}</p>{/if}
        <h2 class="text-sm font-medium">{t('kundenportal.portal.history')}</h2>
        <ol class="space-y-3">
          {#each ticket.history as event (event.id)}
            <li class="text-sm">
              {#if event.kind === 'comment'}
                <div class="rounded-md border p-3 {event.from_customer ? 'bg-muted/40' : 'border-primary/30 bg-primary/5'}">
                  <div class="mb-1 text-xs text-muted-foreground"><span class="font-medium text-foreground">{who(event)}</span> · {when(event.created_at)}</div>
                  <p class="whitespace-pre-line">{event.body}</p>
                  {#if event.attachments?.length}<div class="mt-2"><FileAttachments files={event.attachments} /></div>{/if}
                </div>
              {:else}
                <div class="text-xs text-muted-foreground">
                  {event.kind === 'created'
                    ? t('kundenportal.portal.createdEvent')
                    : event.kind === 'cancelled'
                    ? t('kundenportal.portal.cancelledEvent')
                    : t('kundenportal.portal.statusEvent', { status: t(statusKey(event.status_to)) })} · {when(event.created_at)}
                </div>
                {#if event.attachments?.length}<div class="mt-2"><FileAttachments files={event.attachments} /></div>{/if}
              {/if}
            </li>
          {/each}
        </ol>
        {#if !preview}
          <form class="space-y-2" onsubmit={send}>
            <Textarea rows={4} placeholder={t('kundenportal.portal.reply')} aria-label={t('kundenportal.portal.reply')} bind:value={body} />
            <div class="flex flex-wrap items-center gap-2">
              <Button type="submit" disabled={sending || !body.trim()}>{t('kundenportal.portal.replySend')}</Button>
              <FilePicker bind:files disabled={sending} ontoolarge={(message) => toast.error(message)} />
            </div>
          </form>
        {/if}
      </div>
    </div>
  {/if}
</PageShell>
