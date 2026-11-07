<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import FileAttachments from '#core/design/FileAttachments.svelte';
  import FilePicker from '#core/design/FilePicker.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { addComment, deleteAttachment, uploadAttachments, type TicketAttachment } from '../lib/api';
  import { describeEvent, splitLink } from '../lib/history';
  import TemplatePicker from './TemplatePicker.svelte';
  import { memberName } from '../lib/status';
  import type { TeamMember, TicketEvent } from '../types';

  /**
   * Der Verlauf eines Tickets, älteste zuerst, darunter das Feld für einen Kommentar. Anhänge stehen
   * an ihrem Eintrag; die an einer internen Notiz sieht nur das Team.
   *
   * Neben dem Feld ein Platz für andere (`tickets.reply.assist`, etwa der Knopf der KI aus der
   * Erweiterung `tickets.ki`): sie bekommen den Text und ändern ihn über `setValue`, mehr nicht.
   * Über dem Feld ein zweiter (`tickets.reply.draft`, etwa ein Entwurf der KI zum Übernehmen).
   */
  interface Props {
    ticketId: string;
    events: TicketEvent[];
    team: Map<number, TeamMember>;
    attachments?: TicketAttachment[];
    oncomment: (event: TicketEvent) => void;
    /** Anhänge kamen dazu oder gingen weg - der Aufrufer lädt neu. */
    onattachments?: () => void;
    /** Schlüssel → Name der Kategorien (Ticket 0.6), für Änderungen im Verlauf. */
    categories?: Record<string, string>;
  }

  let { ticketId, events, team, attachments = [], oncomment, onattachments, categories = {} }: Props = $props();

  let files = $state<File[]>([]);
  const filesOf = (eventId: string) => attachments.filter((a) => a.event_id === eventId);

  async function remove(file: { id: string }) {
    try {
      await deleteAttachment(file.id);
      onattachments?.();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  let body = $state('');
  let sending = $state(false);
  /** Antwort an den Kunden statt interner Notiz - bewusst aus, damit nichts aus Versehen hinausgeht. */
  let toCustomer = $state(false);

  const who = (event: TicketEvent) =>
    (event.user_id != null && memberName(team.get(event.user_id))) ||
    // Aus einem anderen System eingespielt (Nextcloud Deck): der Name von dort.
    event.author_name ||
    // Kunden stehen nicht in der Liste des Teams.
    (event.from_customer ? t('tickets.history.fromCustomer') : t('tickets.history.someone'));
  const when = (iso: string) =>
    new Date(iso).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' });

  async function send(event: SubmitEvent) {
    event.preventDefault();
    if (!body.trim()) return;
    sending = true;
    try {
      const created = await addComment(ticketId, body, toCustomer);
      oncomment(created);
      body = '';
      toCustomer = false;
      if (files.length) {
        try {
          await uploadAttachments(ticketId, files, created.id);
        } finally {
          files = [];
          onattachments?.();
        }
      }
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      sending = false;
    }
  }
</script>

<div class="space-y-4">
  <ol class="space-y-3">
    {#each events as event (event.id)}
      <li class="text-sm">
        {#if event.kind === 'comment'}
          <!-- Was der Kunde liest, ist abgesetzt; interne Notizen bleiben grau. -->
          <div class="rounded-md border p-3 {event.public ? 'border-primary/30 bg-primary/5' : 'bg-muted/40'}">
            <div class="mb-1 flex flex-wrap items-center gap-x-1.5 text-xs text-muted-foreground">
              <span class="font-medium text-foreground">{who(event)}</span>
              {#if event.from_customer}<Badge variant="outline">{t('tickets.history.fromCustomer')}</Badge>
              {:else if event.public}<span>{t('tickets.history.toCustomer')}</span>{/if}
              <span>· {when(event.created_at)}</span>
              {#if event.merged_from}<Badge variant="outline">{t('tickets.history.from', { number: formatNumber(event.merged_from) })}</Badge>{/if}
            </div>
            <p class="whitespace-pre-line">{event.body}</p>
            {#if filesOf(event.id).length}
              <div class="mt-2"><FileAttachments files={filesOf(event.id)} onremove={remove} /></div>
            {/if}
          </div>
        {:else}
          <div class="flex flex-wrap gap-x-2 text-xs text-muted-foreground">
            <span class="font-medium text-foreground">{who(event)}</span>
            {#if splitLink(event)}
              <!-- Aufgeteilt (Ticket 0.7): der Verweis führt zum anderen Ticket. -->
              {#each describeEvent(event, team, t, categories) as line (line)}<a href="/tickets/ticket/{splitLink(event)}" class="text-primary hover:underline">{line}</a>{/each}
            {:else}
              {#each describeEvent(event, team, t, categories) as line (line)}<span>{line}</span>{/each}
            {/if}
            <span>· {when(event.created_at)}</span>
            {#if event.merged_from && event.kind !== 'merged'}<span>· {t('tickets.history.from', { number: formatNumber(event.merged_from) })}</span>{/if}
          </div>
          {#if event.kind === 'merged' && event.body}
            <p class="mt-1 rounded-md border bg-muted/40 p-3 whitespace-pre-line">{event.body}</p>
          {/if}
          {#if filesOf(event.id).length}
            <div class="mt-2"><FileAttachments files={filesOf(event.id)} onremove={remove} /></div>
          {/if}
        {/if}
      </li>
    {/each}
  </ol>
  <form class="space-y-2" onsubmit={send}>
    <Contributions name="tickets.reply.draft" props={{ setValue: (text: string) => (body = text), context: { kind: 'tickets.ticket', id: ticketId } }} />
    <Textarea rows={3} placeholder={t('tickets.comment.placeholder')} aria-label={t('tickets.comment.placeholder')} bind:value={body} />
    <div class="flex flex-wrap items-center gap-2">
      <Contributions
        name="tickets.reply.assist"
        props={{ value: body, setValue: (text: string) => (body = text), context: { kind: 'tickets.ticket', id: ticketId } }}
      />
      <TemplatePicker {ticketId} value={body} setValue={(text: string) => (body = text)} />
      <FilePicker bind:files disabled={sending} ontoolarge={(message) => toast.error(message)} />
      <Button type="submit" variant="outline" size="sm" disabled={sending || !body.trim()}>
        {toCustomer ? t('tickets.comment.sendPublic') : t('tickets.comment.send')}
      </Button>
      <div class="flex items-center gap-1.5">
        <Switch id="comment-public-{ticketId}" bind:checked={toCustomer} />
        <Label for="comment-public-{ticketId}" class="text-sm font-normal">{t('tickets.comment.public')}</Label>
        <InfoHint text={t('tickets.comment.publicHint')} />
      </div>
    </div>
  </form>
</div>
