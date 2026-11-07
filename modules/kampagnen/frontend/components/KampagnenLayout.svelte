<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { ChartColumn, FileText, Inbox, Settings } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten der Kampagnen in der Seitenleiste; „Formulare“ und „Einstellungen“ nur für Administratoren. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'uebersicht', label: t('kampagnen.nav.overview'), href: '/kampagnen', icon: ChartColumn },
        { id: 'einsendungen', label: t('kampagnen.nav.submissions'), href: '/kampagnen/einsendungen', icon: Inbox },
        ...($currentUser?.is_staff
          ? [{ id: 'formulare', label: t('kampagnen.nav.forms'), href: '/kampagnen/formulare', icon: FileText }]
          : [])
      ]
    },
    ...($currentUser?.is_staff
      ? [{ items: [{ id: 'einstellungen', label: t('kampagnen.nav.settings'), href: '/kampagnen/einstellungen', icon: Settings }] }]
      : [])
  ]);

  const pfad = $derived(page.url.pathname);
  const activeId = $derived(
    pfad.startsWith('/kampagnen/einstellungen')
      ? 'einstellungen'
      : pfad.startsWith('/kampagnen/formulare')
      ? 'formulare'
      : pfad.startsWith('/kampagnen/einsendungen') || pfad.startsWith('/kampagnen/leads')
        ? 'einsendungen'
        : 'uebersicht'
  );
</script>

<AppSidebarLayout title={t('kampagnen.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
