<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { FlaskConical, Settings } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten des Moduls in der Seitenleiste - Reiter in der Kopfzeile gibt es nicht. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'uebersicht', label: t('demo.nav.overview'), href: '/demo', icon: FlaskConical }] },
    { items: [{ id: 'einstellungen', label: t('demo.nav.settings'), href: '/demo/einstellungen', icon: Settings }] }
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/demo/einstellungen') ? 'einstellungen' : 'uebersicht');
</script>

<AppSidebarLayout title={t('demo.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
