<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { Clock, FileText, Settings, Users } from '@lucide/svelte';
  import { currentUser } from '#core/auth/auth.ts';

  /**
   * Die Seiten der App „Skript üben“ in der Seitenleiste - statt Reitern in der
   * Kopfzeile. Ein einzelnes Skript hat seine eigene Leiste (`ScriptLayout`)
   * mit den Modi und dem Weg zurück hierher.
   */
  let { children }: { children: Snippet } = $props();

  /** Seiten der App selbst; alles andere unter `/scripts/…` ist ein Skript. */
  const APP_PAGES = new Set(['practice', 'einstellungen', 'import', 'team']);

  /** Der Lernstand des Teams nur mit dem Recht `scripts.team` - geprüft wird am Server. */
  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'all', label: t('scripts.ui.alleSkripte'), href: '/scripts', icon: FileText },
        { id: 'practice', label: t('scripts.module.due'), href: '/scripts/practice', icon: Clock },
        ...($currentUser?.rights?.includes('scripts.team')
          ? [{ id: 'team', label: t('scripts.team.title'), href: '/scripts/team', icon: Users }]
          : []),
        { id: 'einstellungen', label: t('scripts.module.settings'), href: '/scripts/einstellungen', icon: Settings }
      ]
    }
  ]);

  const segment = $derived(page.url.pathname.split('/')[2] ?? '');
  const inScript = $derived(segment !== '' && !APP_PAGES.has(segment));
  const activeId = $derived(segment === 'practice' || segment === 'einstellungen' || segment === 'team' ? segment : 'all');
</script>

{#if inScript}
  {@render children()}
{:else}
  <AppSidebarLayout title={t('scripts.ui.skripte')} {groups} {activeId}>
    {@render children()}
  </AppSidebarLayout>
{/if}
