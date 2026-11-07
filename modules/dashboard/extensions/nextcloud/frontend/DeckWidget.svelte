<!--
  Deck-Aufgaben: die offenen Karten eines Boards, nach Fälligkeit - Titel, darunter klein Spalte
  und Fälligkeit. Ein Klick öffnet die Karte in Nextcloud (neuer Tab, über `safeWebUrl`). Die
  Daten holt der Server (`/api/dashboard/nextcloud/cards`); hier alle zwei Minuten neu.
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { CONNECTIONS_HREF, WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { daysUntil, dueLabel, dueTone, loadCards, type DeckCards, type DeckConfig } from './deck';

  let { config, report, editing }: WidgetProps<Partial<DeckConfig>> = $props();
  let data = $state<DeckCards | null>(null);
  let error = $state('');
  let now = $state(new Date());

  const TONE = { overdue: 'text-destructive', today: 'text-warning-subtle-foreground', soon: 'text-foreground', later: 'text-muted-foreground' };

  async function refresh() {
    if (!config.board) return;
    try {
      data = await loadCards(config);
      error = '';
      now = new Date();
      const overdue = data.cards.filter((c) => c.due && daysUntil(c.due, now) < 0).length;
      report(
        overdue
          ? { tone: 'warning', label: t('dashboard.nextcloud.deck.overdue', { count: overdue }) }
          : { tone: 'neutral', label: t('dashboard.nextcloud.deck.open', { count: data.total }) }
      );
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.nextcloud.deck.failed') });
    }
  }

  $effect(() => {
    // Neu laden, wenn sich die Einstellungen ändern - und alle zwei Minuten.
    void [config.board, config.stacks, config.mine, config.user, config.limit];
    data = null;
    void refresh();
    const timer = setInterval(refresh, 120_000);
    return () => clearInterval(timer);
  });
</script>

{#if !config.board}
  <WidgetNotice kind="setup" text={t('dashboard.nextcloud.deck.chooseBoard')} />
{:else if error}
  <!-- Der Fehler liegt fast immer an der Verbindung - beheben kann ihn nur ein Administrator. -->
  <WidgetNotice
    kind="error"
    text={t('dashboard.nextcloud.deck.failed')}
    detail={error}
    action={$currentUser?.is_staff ? { label: t('dashboard.nextcloud.connections'), href: CONNECTIONS_HREF } : undefined}
  />
{:else if !data}
  <WidgetNotice kind="loading" text={t('dashboard.nextcloud.deck.loading')} />
{:else if data.cards.length === 0}
  <WidgetNotice kind="empty" text={t('dashboard.nextcloud.deck.none')} />
{:else}
  <ScrollArea class="h-full">
    <ul class="space-y-0.5 pr-2 {editing ? 'pointer-events-none' : ''}">
      {#each data.cards as card (card.id)}
        {@const days = card.due ? daysUntil(card.due, now) : null}
        <li>
          <a
            href={safeWebUrl(card.url)}
            target="_blank"
            rel="noopener noreferrer"
            class="block rounded-md px-2 py-1.5 hover:bg-accent"
            title={card.assigned.length ? t('dashboard.nextcloud.deck.assigned', { names: card.assigned.map((a) => a.name).join(', ') }) : undefined}
          >
            <span class="block truncate text-sm">{card.title}</span>
            <span class="flex gap-1.5 text-xs text-muted-foreground">
              {#if days !== null}
                <span class="{TONE[dueTone(days)]} tabular-nums">{dueLabel(days, language.locale)}</span>
                <span aria-hidden="true">·</span>
              {/if}
              <span class="truncate">{card.stack}</span>
            </span>
          </a>
        </li>
      {/each}
      {#if data.total > data.cards.length}
        <li>
          <a href={safeWebUrl(data.board.url)} target="_blank" rel="noopener noreferrer" class="block px-2 py-1 text-xs text-muted-foreground hover:text-foreground">
            {t('dashboard.nextcloud.deck.more', { count: data.total - data.cards.length })}
          </a>
        </li>
      {/if}
    </ul>
  </ScrollArea>
{/if}
