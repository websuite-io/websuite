<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { Settings, Workflow } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten von Automationen in der Seitenleiste - das Modul sehen nur Administratoren. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'liste', label: t('automationen.nav.list'), href: '/automationen', icon: Workflow }] },
    { items: [{ id: 'einstellungen', label: t('automationen.nav.settings'), href: '/automationen/einstellungen', icon: Settings }] }
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/automationen/einstellungen') ? 'einstellungen' : 'liste');
</script>

<AppSidebarLayout title={t('automationen.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
