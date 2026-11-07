<script lang="ts">
  import { tick } from 'svelte';
  import { Sparkles } from '@lucide/svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { errorText, messageText, segments } from '../chatText';
  import type { ChatSession } from '../session.svelte';
  import Markdown from './Markdown.svelte';
  import PromptInput from './PromptInput.svelte';
  import ToolCallLine from './ToolCallLine.svelte';
  import ToolPicker from './ToolPicker.svelte';

  /**
   * Eine Unterhaltung: Verlauf oben, Eingabe unten. Dieselbe Ansicht im Mini-Chat, im Fenster und
   * auf `/ki` - die Sitzung (`ChatSession`) bringt der Aufrufer mit.
   *
   * Der Verlauf folgt einer kommenden Antwort nach unten, solange man nicht selbst hochgescrollt hat.
   */
  let {
    session,
    compact = false,
    autofocus = false,
    emptyText,
    placeholder,
    linkFilter,
    tools = false
  }: {
    session: ChatSession;
    compact?: boolean;
    autofocus?: boolean;
    /** Was der leere Verlauf sagt - Vorgabe „Frag mich etwas.“ */
    emptyText?: string;
    /** Der Platzhalter der Eingabe - Vorgabe „Nachricht an die KI“. */
    placeholder?: string;
    /** Engt Links in Antworten ein (`Markdown`) - etwa im Kunden-Portal nur eigene Adressen. */
    linkFilter?: (href: string) => string | undefined;
    /** Werkzeuge der MCP-Verbindungen anbieten (KI 0.4) - nur im Chat des Teams, nie im Portal. */
    tools?: boolean;
  } = $props();

  let scroller = $state<HTMLDivElement | null>(null);
  let follow = true;

  const messages = $derived(session.chat.messages);
  const status = $derived(session.chat.status);
  const waiting = $derived(status === 'submitted');
  const last = $derived(messages.at(-1));
  const lastLength = $derived(last ? messageText(last).length + last.parts.length : 0);

  function onscroll() {
    if (!scroller) return;
    follow = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 48;
  }

  $effect(() => {
    void messages.length;
    void lastLength;
    void waiting;
    if (!follow) return;
    void tick().then(() => scroller?.scrollTo({ top: scroller.scrollHeight }));
  });

  // Eine andere Unterhaltung: wieder unten anfangen.
  $effect(() => {
    void session.chat;
    follow = true;
  });

  function send(text: string) {
    follow = true;
    session.send(text);
  }
</script>

<div class="flex h-full min-h-0 flex-col gap-2">
  <div
    bind:this={scroller}
    {onscroll}
    class="min-h-0 flex-1 overflow-y-auto overscroll-contain {compact ? 'px-1' : 'px-1 sm:px-2'}"
    aria-live="polite"
    aria-busy={session.busy}
  >
    {#if session.loading}
      <div class="space-y-2 py-2">
        <Skeleton class="ml-auto h-8 w-2/3" />
        <Skeleton class="h-16 w-full" />
      </div>
    {:else if session.loadError}
      <p class="py-2 text-sm text-destructive">{session.loadError}</p>
    {:else if !messages.length}
      <div class="flex h-full flex-col items-center justify-center gap-2 text-muted-foreground">
        <Sparkles class="size-6" />
        <p class="text-sm">{emptyText ?? t('ki.empty')}</p>
      </div>
    {:else}
      <ol class="space-y-4 py-2">
        {#each messages as message (message.id)}
          <li class={message.role === 'user' ? 'flex justify-end' : ''}>
            {#if message.role === 'user'}
              <p class="max-w-[85%] rounded-lg bg-primary/10 px-3 py-2 text-sm whitespace-pre-wrap break-words">
                {messageText(message)}
              </p>
            {:else}
              <div class="space-y-2">
                {#each segments(message) as segment, index (index)}
                  {#if segment.kind === 'text'}
                    <Markdown content={segment.text} streaming={message === last && status === 'streaming'} {linkFilter} />
                  {:else}
                    <ToolCallLine
                      tool={segment.tool}
                      busy={session.busy}
                      onconfirm={tools && message === last ? (action) => session.confirm(segment.tool.id, action) : undefined}
                    />
                  {/if}
                {/each}
              </div>
            {/if}
          </li>
        {/each}
        {#if waiting}
          <li class="flex gap-1 py-1" aria-label={t('ki.thinking')}>
            <span class="size-1.5 animate-pulse rounded-full bg-muted-foreground"></span>
            <span class="size-1.5 animate-pulse rounded-full bg-muted-foreground [animation-delay:150ms]"></span>
            <span class="size-1.5 animate-pulse rounded-full bg-muted-foreground [animation-delay:300ms]"></span>
          </li>
        {/if}
      </ol>
      {#if session.chat.error}
        <p class="pb-2 text-sm text-destructive" role="alert">{errorText(session.chat.error, t('ki.error'))}</p>
      {/if}
    {/if}
  </div>
  {#if tools}
    <ToolPicker {session} />
  {/if}
  <PromptInput busy={session.busy} disabled={session.loading} onsend={send} onstop={() => session.stop()} {autofocus} focusKey={session.chat} {placeholder} />
</div>
