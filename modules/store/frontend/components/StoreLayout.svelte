<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { Package, Settings } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten des Store in der Seitenleiste: der Store und seine Einstellungen (Community-Quellen). */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'store', label: t('store.nav.store'), href: '/store', icon: Package }] },
    { items: [{ id: 'einstellungen', label: t('store.nav.settings'), href: '/store/einstellungen', icon: Settings }] }
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/store/einstellungen') ? 'einstellungen' : 'store');
</script>

<AppSidebarLayout title="Store" {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
