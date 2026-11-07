<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount, type Component } from 'svelte';
  import { page } from '$app/state';
  import { Info } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { ADMIN_AREAS, type AdminItem } from '#modules/libreworkspace/frontend/ws/admin/structure.ts';
  import AppStore from '#modules/libreworkspace/frontend/ws/components/admin/AppStore.svelte';
  import DashboardTiles from '#modules/libreworkspace/frontend/ws/components/admin/DashboardTiles.svelte';
  import AppList from '#modules/libreworkspace/frontend/ws/components/admin/AppList.svelte';
  import Users from '#modules/libreworkspace/frontend/ws/components/admin/Users.svelte';
  import Groups from '#modules/libreworkspace/frontend/ws/components/admin/Groups.svelte';
  import Backups from '../components/Backups.svelte';
  import FooterImport from '../components/FooterImport.svelte';
  import NotConfigured from '../components/NotConfigured.svelte';
  import { loadInfo } from '../lib/api';

  /**
   * Die Verwaltung - das Admin-Portal aus WebSuite, gegliedert wie dort
   * (`admin/structure.ts`). Was dort gebaut war, ist hier: Kacheln, Footer,
   * installierte Apps, App Center. Die übrigen Bereiche verlinken ins Portal von
   * Libre Workspace, bis das Modul sie selbst kann (0.4).
   */

  const PANELS: Record<string, Component> = {
    'dashboard/tiles': DashboardTiles,
    'dashboard/footer': FooterImport,
    'apps/store': AppStore,
    'users/users': Users,
    'users/groups': Groups,
    'system-administration/backups': Backups
  };

  let info = $state<{ configured: boolean; is_staff: boolean; portal_url: string } | null>(null);
  let error = $state('');

  const key = $derived(page.url.searchParams.get('bereich') ?? 'apps/installed');
  const selected = $derived.by(() => {
    for (const area of ADMIN_AREAS) {
      const item = area.items.find((i) => `${area.id}/${i.id}` === key);
      if (item) return { area, item };
    }
    return null;
  });
  const Panel = $derived(PANELS[key]);

  function legacyUrl(item: AdminItem): string | null {
    if (!item.legacy || !info?.portal_url) return null;
    return `${info.portal_url}${item.legacy.path}`;
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      info = await loadInfo();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });
</script>

<svelte:head><title>{t('libreworkspace.server.adminTitle')}</title></svelte:head>

{#if error}
  <div class="p-6"><NotConfigured message={error} staff /></div>
{:else if info && !info.is_staff}
  <p class="p-6 text-sm text-muted-foreground">{t('libreworkspace.ui.dieVerwaltungIstNurFuer')}</p>
{:else if info}
  <!-- Die Bereiche stehen in der Seitenleiste der App (`ServerLayout`). -->
  <div>
    <section class="min-w-0">
      {#if selected}
        <!-- Die Beschreibung erst beim Überfahren der Überschrift, wie in den Einstellungen. -->
        <h1 class="text-2xl font-bold tracking-tight">
          {#if selected.item.description}
            <Hint text={t(selected.item.description)} delay={150} side="bottom">
              <span class="group/titel inline-flex cursor-help items-center gap-1.5">
                {t(selected.item.label)}
                <Info class="size-4 text-muted-foreground/60 transition-colors group-hover/titel:text-foreground" />
              </span>
            </Hint>
          {:else}
            {t(selected.item.label)}
          {/if}
        </h1>
        <div class="h-5"></div>
        {#if key === 'apps/installed'}
          <AppList mode="installed" />
        {:else if Panel}
          <svelte:boundary>
            <Panel />
            {#snippet failed(e)}<p class="text-sm text-destructive">{String(e)}</p>{/snippet}
          </svelte:boundary>
        {:else}
          <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">
            {t('libreworkspace.server.areaLater')}
            {#if legacyUrl(selected.item)}{t('libreworkspace.server.areaUntilThen')}
              <a href={legacyUrl(selected.item)} target="_blank" rel="noreferrer" class="underline hover:text-foreground">{t('libreworkspace.ui.imPortalVonLibreWorkspace')}</a>.{:else if !info.portal_url}
              {t('libreworkspace.server.areaPortalBefore')} <code>MODULSTACK_LW_PORTAL_URL</code> {t('libreworkspace.server.areaPortalAfter')}{/if}

          </div>
        {/if}
      {/if}
    </section>
  </div>
{/if}
