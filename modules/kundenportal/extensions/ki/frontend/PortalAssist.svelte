<script lang="ts">
  import { onMount } from 'svelte';
  import { MessageSquarePlus, Sparkles, SquarePen } from '@lucide/svelte';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ChatPanel } from '#modules/ki/public/index.ts';
  import { canWrite, openNewRequest } from '#modules/kundenportal/public/index.ts';
  import { loadPortalKiStatus, type PortalKiStatus } from './api';
  import { portalLink, requestFromChat } from './assist';
  import { session } from './session.svelte';

  /**
   * „Fragen Sie uns“ (Platz `kundenportal.portal.assist`): der runde Knopf unten rechts im Portal
   * und darüber der Chat - dieselben Bausteine wie der Chat des Teams (`modules/ki/public`), aber
   * an `/api/portal/ki/ask`, mit dem Verlauf im Rumpf: gespeichert wird nichts, die Unterhaltung
   * lebt in `session.svelte.ts`, bis der Browser die Seite neu lädt.
   *
   * Nur, wenn der Server es erlaubt (`/api/portal/ki/status`: an, KI-Dienst da, nicht die
   * Kundenansicht). „Daraus ein Anliegen machen“ übernimmt Frage und Antwort ins neue Anliegen -
   * nur für Zugänge, die schreiben dürfen.
   */
  let open = $state(false);
  let status = $state<PortalKiStatus | null>(null);

  onMount(async () => {
    status = await loadPortalKiStatus().catch(() => null);
  });

  const shown = $derived(Boolean(status?.ready));
  const request = $derived(
    requestFromChat(session.chat.messages, { question: t('kundenportal.ki.request.question'), answer: t('kundenportal.ki.request.answer') })
  );

  function toRequest() {
    if (!request) return;
    open = false;
    openNewRequest(request);
  }
</script>

{#if shown}
  <Popover.Root bind:open>
    <Hint text={t('kundenportal.ki.button')} side="left">
      <Popover.Trigger
        class="flex items-center gap-2 rounded-full border bg-card px-4 py-3 text-sm font-medium text-primary shadow-lg transition-colors hover:bg-muted data-[state=open]:bg-muted"
        aria-label={t('kundenportal.ki.button')}
      >
        <Sparkles class="size-5" />
        <span class="hidden sm:inline">{t('kundenportal.ki.button')}</span>
      </Popover.Trigger>
    </Hint>
    <Popover.Content
      side="top"
      align="end"
      sideOffset={8}
      collisionPadding={16}
      class="flex h-[min(560px,calc(100dvh-8rem))] w-[min(400px,calc(100vw-2rem))] flex-col gap-2 bg-popover p-2 backdrop-blur-none"
    >
      <div class="flex items-center gap-1">
        <p class="min-w-0 flex-1 truncate px-1 text-sm font-medium">{t('kundenportal.ki.title')}</p>
        {#if request && canWrite()}
          <Hint text={t('kundenportal.ki.toRequestHint')}>
            <Button variant="ghost" size="icon-sm" onclick={toRequest} disabled={session.busy} aria-label={t('kundenportal.ki.toRequest')}>
              <MessageSquarePlus />
            </Button>
          </Hint>
        {/if}
        <Hint text={t('kundenportal.ki.new')}>
          <Button variant="ghost" size="icon-sm" onclick={() => session.reset()} disabled={session.busy} aria-label={t('kundenportal.ki.new')}>
            <SquarePen />
          </Button>
        </Hint>
      </div>
      <div class="min-h-0 flex-1">
        <ChatPanel {session} compact autofocus emptyText={t('kundenportal.ki.empty')} placeholder={t('kundenportal.ki.placeholder')} linkFilter={(href) => portalLink(href)} />
      </div>
      <p class="px-1 text-xs text-muted-foreground">{t('kundenportal.ki.notice')}</p>
    </Popover.Content>
  </Popover.Root>
{/if}
