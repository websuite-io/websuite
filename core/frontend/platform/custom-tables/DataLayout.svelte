<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { icon } from '#core/shell/icons.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { tableHref } from '#core/api/customTables.ts';
  import { customTables } from './customTablesState.svelte.ts';

  /**
   * Die App „Daten“ (Core 1.3.4, Stufe 4): links je eigene Tabelle ein Eintrag mit ihrem Symbol -
   * die, die dieses Konto lesen darf und die im App-Menü stehen sollen; die offene immer.
   */
  let { children }: { children: Snippet } = $props();

  const slug = $derived(page.params.slug ?? '');
  const tables = $derived(customTables.ensure());
  const groups = $derived<SideGroup[]>([
    {
      items: tables
        .filter((table) => table.in_menu || table.slug === slug)
        .map((table) => ({ id: table.slug, label: table.plural, href: tableHref(table), icon: icon(table.icon) }))
    }
  ]);
</script>

<AppSidebarLayout title={t('data.title')} {groups} activeId={slug || null}>
  {@render children()}
</AppSidebarLayout>
