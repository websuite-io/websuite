<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { Receipt, Settings } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten der Buchhaltung in der Seitenleiste; „Einstellungen“ nur für Administratoren. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'offen', label: t('erpnext.nav.open'), href: '/erpnext', icon: Receipt }] },
    ...($currentUser?.is_staff
      ? [{ items: [{ id: 'einstellungen', label: t('erpnext.nav.settings'), href: '/erpnext/einstellungen', icon: Settings }] }]
      : [])
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/erpnext/einstellungen') ? 'einstellungen' : 'offen');
</script>

<AppSidebarLayout title="Buchhaltung" {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
