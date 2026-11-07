<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { Bot, Code, Download, File, FileText, Link2, Plus, Send, ShieldAlert, X } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadThread, removeLink, sendReply, type MailLink, type MailMessage, type Thread } from '../api';
  import LinkDialog from '../components/LinkDialog.svelte';
  import MailHtml from '../components/MailHtml.svelte';
  import MailText from '../components/MailText.svelte';
  import { formatSize, senderName } from '../lib/text';

  /** Eine Unterhaltung: alle Mails, älteste zuerst; Zuordnung und Antwort darunter. */
  let id = $derived(page.params.id ?? '');
  let thread = $state<Thread | null>(null);
  let failed = $state('');
  let reply = $state('');
  let sending = $state(false);
  let linking = $state(false);
  /** Mails, die statt als HTML als Text gezeigt werden (Umschalter je Mail). */
  let asText = $state<Record<string, boolean>>({});

  onMount(() => void requireUser());

  $effect(() => {
    if (id) void load(id);
  });

  async function load(messageId: string) {
    try {
      thread = await loadThread(messageId);
      failed = '';
    } catch (e) {
      failed = (e as Error).message;
    }
  }

  /** Die Zuordnungen der ganzen Unterhaltung - jedes Ziel einmal. */
  let links = $derived.by(() => {
    const seen = new Map<string, { link: MailLink; messageId: string }>();
    for (const message of thread?.messages ?? []) {
      for (const link of message.links ?? []) {
        const key = `${link.target}:${link.target_id}`;
        if (!seen.has(key)) seen.set(key, { link, messageId: message.id });
      }
    }
    return [...seen.values()];
  });
  let latestInbound = $derived([...(thread?.messages ?? [])].reverse().find((m) => m.direction === 'in') ?? thread?.messages.at(-1));

  async function unlink(messageId: string, link: MailLink) {
    try {
      await removeLink(messageId, link.id);
      toast.success(t('mail.links.removed'));
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function send() {
    if (!latestInbound) return;
    if (!reply.trim()) {
      toast.error(t('mail.reply.empty'));
      return;
    }
    sending = true;
    try {
      await sendReply(latestInbound.id, reply);
      reply = '';
      toast.success(t('mail.reply.sent'));
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      sending = false;
    }
  }

  function when(value: string | null): string {
    return value ? new Date(value).toLocaleString(language.locale, { dateStyle: 'medium', timeStyle: 'short' }) : '';
  }

  function recipients(message: MailMessage): string {
    return [...message.to, ...(message.cc ?? [])].map((a) => a.name || a.addr).join(', ');
  }
</script>

<svelte:head><title>{thread?.subject || t('mail.title')}</title></svelte:head>

<PageShell>
  {#if failed}
    <p class="text-sm text-destructive">{failed}</p>
  {:else if !thread}
    <Skeleton class="h-64 w-full" />
  {:else}
    <div class="space-y-8">
      <div class="space-y-1">
        <h1 class="text-2xl font-bold tracking-tight break-words">{thread.subject || t('mail.message.noSubject')}</h1>
        <p class="text-sm text-muted-foreground">{thread.mailbox} · {t(thread.messages.length === 1 ? 'mail.thread.count.one' : 'mail.thread.count', { count: thread.messages.length })}</p>
      </div>

      <div class="grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div class="min-w-0 space-y-4">
          {#each thread.messages as message (message.id)}
            <article class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
              <header class="flex flex-wrap items-start justify-between gap-2">
                <div class="min-w-0 space-y-0.5">
                  <p class="flex items-center gap-2 text-sm font-medium">
                    {#if message.direction === 'out'}<Hint text={t('mail.message.sent')}><Send size={14} class="text-muted-foreground" /></Hint>{/if}
                    <span class="truncate">{senderName(message) || message.from_addr}</span>
                    {#if senderName(message)}<span class="truncate font-normal text-muted-foreground">{message.from_addr}</span>{/if}
                    {#if message.automatic}<Hint text={t('mail.message.automatic')}><Bot size={14} class="text-muted-foreground" /></Hint>{/if}
                    {#if message.direction === 'in' && message.sender_check === 'fail'}<Hint text={t('mail.message.senderFailed')}><ShieldAlert size={14} class="text-destructive" /></Hint>{/if}
                  </p>
                  <p class="truncate text-xs text-muted-foreground">
                    {t('mail.message.toLine', { names: recipients(message) })}{#if message.sent_by}{' · '}{t('mail.message.sentBy', { name: message.sent_by })}{/if}
                  </p>
                </div>
                <div class="flex items-center gap-1.5 text-xs text-muted-foreground">
                  {when(message.date)}
                  {#if message.from_html && (!message.has_html || asText[message.id])}<InfoHint text={t('mail.message.fromHtml')} />{/if}
                  {#if message.truncated}<InfoHint text={t('mail.message.truncated')} />{/if}
                  {#if message.has_html}
                    {@const label = asText[message.id] ? t('mail.html.showHtml') : t('mail.html.showText')}
                    <Hint text={label}>
                      <Button size="icon" variant="ghost" class="size-7" aria-label={label} onclick={() => (asText[message.id] = !asText[message.id])}>
                        {#if asText[message.id]}<Code size={14} />{:else}<FileText size={14} />{/if}
                      </Button>
                    </Hint>
                  {/if}
                </div>
              </header>
              {#if message.has_html && !asText[message.id]}
                <MailHtml messageId={message.id} textLength={message.text?.length ?? 0} />
              {:else}
                <MailText text={message.text ?? ''} />
              {/if}
              {#if message.attachments?.length}
                <div class="flex flex-wrap gap-2">
                  {#each message.attachments as file (file.id)}
                    <Attachment.Root size="sm" class="max-w-64">
                      <Attachment.Media variant="icon"><File /></Attachment.Media>
                      <Attachment.Content class="min-w-0">
                        <Attachment.Title class="truncate">{file.name}</Attachment.Title>
                        <Attachment.Description>{formatSize(file.size)}</Attachment.Description>
                      </Attachment.Content>
                      <Attachment.Actions class="relative z-10">
                        <Hint text={t('mail.attachment.download', { name: file.name })}>
                          <a
                            href={safeHref(`${file.url}?download=true`)}
                            class="inline-flex size-7 items-center justify-center rounded-md hover:bg-muted"
                            aria-label={t('mail.attachment.download', { name: file.name })}><Download size={14} /></a
                          >
                        </Hint>
                      </Attachment.Actions>
                    </Attachment.Root>
                  {/each}
                </div>
              {/if}
            </article>
          {/each}

          {#if thread.can_send && latestInbound}
            <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
              <div class="space-y-1.5">
                <Label for="mail-reply" class="inline-flex items-center gap-1.5">
                  {t('mail.reply.label', { name: latestInbound.reply_address || latestInbound.from_addr })}
                  {#if latestInbound.reply_to_ignored}<InfoHint text={t('mail.reply.replyToIgnored', { address: latestInbound.reply_to ?? '' })} />{/if}
                </Label>
                <Textarea id="mail-reply" rows={6} bind:value={reply} />
              </div>
              <div class="flex justify-end gap-2">
                <Button onclick={send} disabled={sending}><Send size={16} class="mr-1" />{t('mail.reply.send')}</Button>
              </div>
            </section>
          {/if}
        </div>

        <aside class="h-fit space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-sm font-medium">{t('mail.links.title')}</h2>
            <Hint text={t('mail.links.add')}>
              <Button size="icon" variant="ghost" class="size-8" aria-label={t('mail.links.add')} onclick={() => (linking = true)}><Plus size={16} /></Button>
            </Hint>
          </div>
          {#if links.length}
            <ul class="space-y-2">
              {#each links as { link, messageId } (link.id)}
                <li class="flex items-center gap-2 text-sm">
                  <Link2 size={14} class="shrink-0 text-muted-foreground" />
                  <div class="min-w-0 flex-1">
                    {#if safeHref(link.href)}
                      <a href={safeHref(link.href)} class="block truncate hover:underline">{link.label}</a>
                    {:else}
                      <span class="block truncate">{link.label}</span>
                    {/if}
                    <span class="text-xs text-muted-foreground">{t(link.kind)}{link.auto ? ` · ${t('mail.links.auto')}` : ''}</span>
                  </div>
                  <Hint text={t('mail.links.remove')}>
                    <Button size="icon" variant="ghost" class="size-7" aria-label={t('mail.links.remove')} onclick={() => unlink(messageId, link)}><X size={14} /></Button>
                  </Hint>
                </li>
              {/each}
            </ul>
          {:else}
            <p class="text-sm text-muted-foreground">{t('mail.links.none')}</p>
          {/if}
          <Contributions name="mail.message" props={{ messageId: thread.messages[0]?.id, thread }} />
        </aside>
      </div>
    </div>
    <LinkDialog bind:open={linking} messageId={thread.messages[0]?.id ?? ''} onlinked={() => load(id)} />
  {/if}
</PageShell>
