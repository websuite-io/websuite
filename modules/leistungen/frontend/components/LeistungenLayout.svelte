<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { Package, Tag } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten der Leistungen in der Seitenleiste: die Leistungen aller Kunden und der Katalog. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'leistungen', label: t('leistungen.nav.services'), href: '/leistungen', icon: Package },
        { id: 'produkte', label: t('leistungen.nav.products'), href: '/leistungen/produkte', icon: Tag }
      ]
    }
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/leistungen/produkte') ? 'produkte' : 'leistungen');
</script>

<AppSidebarLayout title={t('leistungen.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
