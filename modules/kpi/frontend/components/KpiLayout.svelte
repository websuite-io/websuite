<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { ChartColumn, Plus, Settings } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import { activeItemId, type SideGroup } from '#core/shell/sideList.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { insights } from '../insights.svelte';

  /**
   * KPI: „Neue Auswertung“ und darunter die gespeicherten - jede ihre eigene Seite. Dazu, was
   * Erweiterungen beitragen (`sideGroups: { kpi: … }`, etwa Frappe Insights), und die Einstellungen.
   */
  let { children }: { children: Snippet } = $props();

  const extra = $derived(modules.sideGroups('kpi'));
  const pfad = $derived(page.url.pathname);

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'neu', label: t('kpi.nav.new'), href: '/kpi/neu', icon: Plus }] },
    ...(insights.all.length
      ? [
          {
            label: t('kpi.nav.saved'),
            items: insights.all.map((i) => ({ id: i.id, label: i.name, href: `/kpi/${i.id}`, icon: ChartColumn }))
          }
        ]
      : []),
    ...extra,
    ...($currentUser?.is_staff
      ? [{ items: [{ id: 'einstellungen', label: t('kpi.nav.settings'), href: '/kpi/einstellungen', icon: Settings }] }]
      : [])
  ]);
  const activeId = $derived(
    activeItemId(extra, pfad) ??
      (pfad.startsWith('/kpi/einstellungen') ? 'einstellungen' : (page.params.id ?? (pfad.startsWith('/kpi/neu') ? 'neu' : null)))
  );
</script>

<AppSidebarLayout title={t('kpi.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
