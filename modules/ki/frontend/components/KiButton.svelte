<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { AppWindow, Maximize2, SquarePen, Sparkles } from '@lucide/svelte';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { kiState } from '../session.svelte';
  import ChatPanel from './ChatPanel.svelte';

  /**
   * Der Knopf unten rechts (Steckplatz `floating` der Hülle) und der Mini-Chat darüber.
   *
   * Nur, wenn das Konto chatten darf und eine Verbindung da ist (`/api/ki/status`) - und nicht auf
   * `/ki` selbst, dort ist die große Ansicht. Die Sitzung liegt in `kiState.mini`: zu und wieder auf,
   * und die Unterhaltung ist noch da, auch eine Antwort, die gerade kommt. Deckend wie ein Dialog,
   * nicht aus Milchglas wie ein Menü - darin wird gelesen.
   */
  let open = $state(false);
  const session = kiState.mini;

  onMount(() => {
    void kiState.refreshStatus();
  });

  const shown = $derived(
    Boolean(kiState.status?.ready) && !(page.url.pathname === '/ki' || page.url.pathname.startsWith('/ki/'))
  );

  function large() {
    open = false;
    void goto(session.conversationId ? `/ki/${session.conversationId}` : '/ki');
  }

  function asWindow() {
    open = false;
    const id = session.conversationId;
    windowManager.open({
      id: `ki.chat.${id ?? 'neu'}`,
      kind: 'ki.chat',
      title: session.title || t('ki.window.title'),
      params: { conversation: id }
    });
    session.reset();
  }
</script>

{#if shown}
  <Popover.Root bind:open>
    <Hint text={t('ki.button')} side="left">
      <Popover.Trigger
        class="flex size-12 items-center justify-center rounded-full border bg-card text-primary shadow-lg transition-colors hover:bg-muted data-[state=open]:bg-muted"
        aria-label={t('ki.button')}
      >
        <Sparkles class="size-5" />
      </Popover.Trigger>
    </Hint>
    <Popover.Content
      side="top"
      align="end"
      sideOffset={8}
      class="h-[min(560px,calc(100dvh-8rem))] w-[min(380px,calc(100vw-2rem))] gap-2 bg-popover p-2 backdrop-blur-none"
    >
      <div class="flex items-center gap-1">
        <p class="min-w-0 flex-1 truncate px-1 text-sm font-medium">{session.title || t('ki.title')}</p>
        <Hint text={t('ki.new')}>
          <Button variant="ghost" size="icon-sm" onclick={() => session.reset()} disabled={session.busy} aria-label={t('ki.new')}>
            <SquarePen />
          </Button>
        </Hint>
        <Hint text={t('ki.large')}>
          <Button variant="ghost" size="icon-sm" onclick={large} disabled={session.busy} aria-label={t('ki.large')}>
            <Maximize2 />
          </Button>
        </Hint>
        {#if windowManager.available}
          <Hint text={t('ki.asWindow')}>
            <Button variant="ghost" size="icon-sm" onclick={asWindow} disabled={session.busy} aria-label={t('ki.asWindow')}>
              <AppWindow />
            </Button>
          </Hint>
        {/if}
      </div>
      <div class="min-h-0 flex-1">
        <ChatPanel {session} compact autofocus tools />
      </div>
    </Popover.Content>
  </Popover.Root>
{/if}
