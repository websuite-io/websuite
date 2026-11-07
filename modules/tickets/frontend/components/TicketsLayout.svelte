<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { Settings, Ticket, User, UserX, Users } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { countMineOpen, loadRouting, type RoutingOverview } from '../lib/api';
  import { viewHref, viewOf } from '../lib/views';

  /**
   * Die Seiten der Tickets in der Seitenleiste; „Einstellungen“ nur für Administratoren - dort
   * richten Erweiterungen wie Frappe Helpdesk und Nextcloud Deck ihre Anbindung ein.
   */
  let { children }: { children: Snippet } = $props();

  /**
   * Eine Seite ohne Anmeldung unter `/tickets` (`public` in `register()`, etwa die Bewertung aus der Mail
   * von `tickets.zufriedenheit`) - ohne Seitenleiste und ohne Abfragen, die ein Abgemeldeter nicht bekäme.
   */
  const bare = $derived(modules.isPublic(page.url.pathname));

  /**
   * Die Zahl am Eintrag: mir zugeteilt und noch zu tun (offen, in Arbeit) - wie im Dashboard von
   * „Kaufsignale“ (Tickets 0.5). Neu gezählt bei jedem Seitenwechsel, damit ein erledigtes Ticket
   * gleich wegfällt.
   */
  let mine = $state<number | null>(null);
  $effect(() => {
    void page.url.pathname;
    const user = $currentUser;
    if (!user || bare) return;
    countMineOpen(user.id).then((n) => (mine = n));
  });

  /** Die Warteschlangen (Ticket 0.6) - „Meine Gruppe“ sind die, in deren Gruppe ich bin. */
  let routing = $state<RoutingOverview | null>(null);
  $effect(() => {
    if ($currentUser && !routing && !bare) void loadRouting().then((r) => (routing = r)).catch(() => {});
  });
  let myQueues = $derived.by(() => {
    const all = new Set([...(routing?.queues ?? []), ...Object.values(routing?.companies ?? {}).flatMap((c) => c.queues)]);
    return ($currentUser?.groups ?? []).filter((g: string) => all.has(g));
  });

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'tickets', label: t('tickets.nav.tickets'), href: '/tickets', icon: Ticket },
        { id: 'mine', label: t('tickets.nav.mine'), href: viewHref('mine', $currentUser?.id ?? '', myQueues), icon: User, count: mine },
        ...(myQueues.length
          ? [{ id: 'group', label: t('tickets.nav.group'), href: viewHref('group', $currentUser?.id ?? '', myQueues), icon: Users }]
          : []),
        { id: 'unassigned', label: t('tickets.nav.unassigned'), href: viewHref('unassigned', '', []), icon: UserX }
      ]
    },
    ...($currentUser?.is_staff
      ? [{ items: [{ id: 'einstellungen', label: t('tickets.nav.settings'), href: '/tickets/einstellungen', icon: Settings }] }]
      : [])
  ]);
  const activeId = $derived(
    page.url.pathname.startsWith('/tickets/einstellungen')
      ? 'einstellungen'
      : page.url.pathname === '/tickets'
        ? (viewOf(page.url.searchParams, String($currentUser?.id ?? '')) ?? 'tickets')
        : 'tickets'
  );
</script>

{#if bare}
  {@render children()}
{:else}
  <AppSidebarLayout title={t('tickets.title')} {groups} {activeId}>
    {@render children()}
  </AppSidebarLayout>
{/if}
