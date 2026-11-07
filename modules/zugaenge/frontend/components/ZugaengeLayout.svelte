<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { KeyRound, Settings } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten von Zugänge in der Seitenleiste. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'teilen', label: t('zugaenge.nav.share'), href: '/zugaenge', icon: KeyRound }] },
    { items: [{ id: 'einstellungen', label: t('zugaenge.nav.settings'), href: '/zugaenge/einstellungen', icon: Settings }] }
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/zugaenge/einstellungen') ? 'einstellungen' : 'teilen');
</script>

<AppSidebarLayout title={t('zugaenge.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
