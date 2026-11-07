<script lang="ts">
  import { page } from '$app/state';
  import { onMount } from 'svelte';
  import { Bot, Inbox, Paperclip, Search, Send } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadThreads, type MailMessage } from '../api';
  import { mailboxes } from '../lib/mailboxes.svelte';
  import { sender } from '../lib/text';

  /** Der Eingang: Unterhaltungen, neueste zuerst - alle, je Postfach oder ohne Zuordnung. */
  let threads = $state<MailMessage[] | null>(null);
  let failed = $state('');
  let query = $state('');
  let timer: ReturnType<typeof setTimeout> | undefined;

  let mailbox = $derived(page.url.searchParams.get('postfach') ?? '');
  let unassigned = $derived(page.url.searchParams.get('ansicht') === 'offen');
  let title = $derived(
    unassigned ? t('mail.inbox.unassigned') : (mailboxes.list.find((m) => m.id === mailbox)?.label ?? t('mail.inbox.title'))
  );

  onMount(() => void requireUser());

  $effect(() => {
    const params = { mailbox, filter: unassigned ? 'unassigned' : '', q: query.trim() };
    clearTimeout(timer);
    timer = setTimeout(() => void load(params), params.q ? 250 : 0);
  });

  async function load(params: { mailbox: string; filter: string; q: string }) {
    try {
      threads = await loadThreads(params);
      failed = '';
    } catch (e) {
      failed = (e as Error).message;
      threads = [];
    }
  }

  function when(value: string | null): string {
    if (!value) return '';
    const date = new Date(value);
    const today = new Date().toDateString() === date.toDateString();
    return today
      ? date.toLocaleTimeString(language.locale, { hour: '2-digit', minute: '2-digit' })
      : date.toLocaleDateString(language.locale, { day: '2-digit', month: '2-digit', year: '2-digit' });
  }
</script>

<svelte:head><title>{title} · {t('mail.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{title}</h1>
      <div class="flex flex-wrap gap-2"><Contributions name="mail.actions" /></div>
    </div>
    <div class="space-y-4">
      <div class="relative max-w-md">
        <Search size={16} class="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted-foreground" />
        <Input class="pl-9" type="search" bind:value={query} placeholder={t('mail.inbox.search')} aria-label={t('mail.inbox.search')} />
      </div>
      {#if failed}
        <p class="text-sm text-destructive">{failed}</p>
      {:else if threads === null}
        <Skeleton class="h-48 w-full" />
      {:else if !threads.length}
        <div class="flex items-center gap-3 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
          <Inbox class="size-5 shrink-0" />
          {query ? t('mail.inbox.noHits') : mailboxes.list.length ? t('mail.inbox.empty') : t('mail.inbox.noMailbox')}
        </div>
      {:else}
        <ul class="divide-y rounded-lg border bg-card">
          {#each threads as thread (thread.id)}
            <li class="relative flex gap-3 p-4 hover:bg-muted/40 sm:px-5">
              <div class="min-w-0 flex-1 space-y-0.5">
                <div class="flex items-center gap-2">
                  <a href="/mail/thread/{thread.id}" class="min-w-0 truncate text-sm font-medium after:absolute after:inset-0">
                    {thread.direction === 'out' ? t('mail.inbox.to', { name: thread.to[0]?.addr ?? '' }) : sender(thread)}
                  </a>
                  {#if (thread.count ?? 1) > 1}<span class="shrink-0 text-xs text-muted-foreground">{thread.count}</span>{/if}
                  {#if thread.direction === 'out'}
                    <Hint text={t('mail.message.sent')}><Send size={12} class="shrink-0 text-muted-foreground" /></Hint>
                  {/if}
                  {#if thread.automatic}
                    <Hint text={t('mail.message.automatic')}><Bot size={12} class="shrink-0 text-muted-foreground" /></Hint>
                  {/if}
                  <span class="ml-auto shrink-0 text-xs text-muted-foreground">{when(thread.date)}</span>
                </div>
                <p class="truncate text-sm">{thread.subject || t('mail.message.noSubject')}</p>
                <p class="truncate text-xs text-muted-foreground">
                  {#if mailboxes.list.length > 1}<span class="mr-1">{thread.mailbox} ·</span>{/if}{thread.preview}
                </p>
              </div>
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  </div>
</PageShell>
