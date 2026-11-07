<script lang="ts">
  import { onMount, type Snippet } from 'svelte';
  import { page } from '$app/state';
  import { MessageSquare, Settings, SquarePen } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { kiState } from '../session.svelte';

  /** Die große Ansicht: links „Neue Unterhaltung“ und die Unterhaltungen, für Administratoren die Einstellungen. */
  let { children }: { children: Snippet } = $props();

  onMount(async () => {
    await kiState.refreshStatus();
    await kiState.refresh();
  });

  const groups: SideGroup[] = $derived([
    ...(kiState.status?.allowed ? [{ items: [{ id: 'neu', label: t('ki.new'), href: '/ki', icon: SquarePen }] }] : []),
    ...(kiState.conversations.length
      ? [
          {
            label: t('ki.nav.conversations'),
            items: kiState.conversations.map((c) => ({
              id: c.id,
              label: c.title || t('ki.untitled'),
              href: `/ki/${c.id}`,
              icon: MessageSquare
            }))
          }
        ]
      : []),
    ...(kiState.status?.admin
      ? [{ items: [{ id: 'einstellungen', label: t('ki.settings.title'), href: '/ki/einstellungen', icon: Settings }] }]
      : [])
  ]);

  const activeId = $derived(
    page.params.id ??
      (page.url.pathname === '/ki' ? 'neu' : page.url.pathname.startsWith('/ki/einstellungen') ? 'einstellungen' : null)
  );
</script>

<AppSidebarLayout title={t('ki.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
