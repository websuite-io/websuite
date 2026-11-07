<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { Bell } from '@lucide/svelte';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadNotifications, markRead, type NotificationItem } from '#core/api/notifications.ts';
  import { formatParams } from '#core/design/numbers.ts';
  import Contributions from '#core/shell/Contributions.svelte';

  /**
   * Die Glocke in der Kopfzeile (Core 1.3.8, Meldungen): was Module einem Konto melden - etwa fällige
   * Übungen. Fragt beim Laden, alle fünf Minuten und wenn das Fenster wieder nach vorn kommt; ohne
   * Meldungen bleibt sie still (kein Punkt).
   *
   * Sie ist auch der eine Ort für „was gerade läuft“: Module tragen eine Statusmarke (Platz
   * `core.notifications.status`, etwa ein drehender Ring) und einen Abschnitt im Menü (Platz
   * `core.notifications.panel`, Prop `close`) bei - etwa die Aufgaben des Servers. Der Core
   * nennt kein Modul beim Namen; so bleibt es ein Symbol in der Kopfzeile statt zwei.
   */
  let items = $state<NotificationItem[]>([]);
  let unread = $state(0);
  let open = $state(false);

  async function refresh() {
    try {
      const list = await loadNotifications();
      items = list.items;
      unread = list.unread;
    } catch {
      // Ohne Antwort bleibt die Glocke, wie sie war - das Verbindungs-Banner sagt den Rest.
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 5 * 60_000);
    const onFocus = () => document.visibilityState === 'visible' && refresh();
    document.addEventListener('visibilitychange', onFocus);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', onFocus);
    };
  });

  const when = $derived(new Intl.DateTimeFormat(language.locale, { dateStyle: 'short', timeStyle: 'short' }));

  async function openItem(item: NotificationItem) {
    if (!item.read) await markRead({ ids: [item.id] });
    open = false;
    await refresh();
    if (item.href.startsWith('/') && !item.href.startsWith('//')) goto(item.href);
  }

  async function readAll() {
    await markRead({ all: true });
    await refresh();
  }

  const label = $derived(unread ? t('notifications.unread', { count: unread }) : t('notifications.title'));
</script>

<Popover.Root bind:open>
  <Popover.Trigger
    class="text-muted-foreground hover:bg-accent hover:text-foreground relative rounded-md p-2 transition-colors data-[state=open]:bg-accent pointer-coarse:p-2.5"
    aria-label={label}
    title={label}
  >
    <Bell class="h-5 w-5" />
    {#if unread}
      <span class="bg-primary ring-background absolute top-1.5 right-1.5 size-2 rounded-full ring-2" aria-hidden="true"></span>
    {/if}
    <Contributions name="core.notifications.status" />
  </Popover.Trigger>
  <Popover.Content align="end" sideOffset={6} class="w-[min(22rem,calc(100vw-1rem))] p-2">
    <Contributions name="core.notifications.panel" props={{ close: () => (open = false) }} />
    <div class="flex items-center justify-between gap-2 px-2 py-1">
      <h2 class="text-sm font-medium">{t('notifications.title')}</h2>
      {#if unread}
        <Button variant="ghost" size="sm" class="h-7 text-xs" onclick={readAll}>{t('notifications.readAll')}</Button>
      {/if}
    </div>
    {#if items.length === 0}
      <p class="text-muted-foreground px-2 py-6 text-center text-sm">{t('notifications.empty')}</p>
    {:else}
      <ul class="max-h-96 space-y-0.5 overflow-y-auto" aria-label={t('notifications.title')}>
        {#each items as item (item.id)}
          <li>
            <button
              type="button"
              class="hover:bg-accent focus-visible:ring-ring flex w-full items-start gap-2 rounded-md px-2 py-2 text-left focus-visible:ring-2 focus-visible:outline-none"
              onclick={() => openItem(item)}
            >
              <span
                class="mt-1.5 size-2 shrink-0 rounded-full {item.read ? 'bg-transparent' : 'bg-primary'}"
                aria-hidden="true"
              ></span>
              <span class="min-w-0 flex-1">
                <span class="block text-sm {item.read ? 'text-muted-foreground' : ''}">{t(item.key, formatParams(item.params))}</span>
                <span class="text-muted-foreground block text-xs">
                  {when.format(new Date(item.created_at))}
                  {#if !item.read}<span class="sr-only">· {t('notifications.new')}</span>{/if}
                </span>
              </span>
            </button>
          </li>
        {/each}
      </ul>
    {/if}
  </Popover.Content>
</Popover.Root>
