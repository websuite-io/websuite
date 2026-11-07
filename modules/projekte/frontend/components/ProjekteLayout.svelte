<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { FileUp, FolderKanban, LayoutTemplate, ListTodo, Settings } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { modules } from '#core/shell/registry.svelte.ts';

  /**
   * Die Seiten der Projekte in der Seitenleiste (Projekt 0.8): Projekte, Meine Aufgaben, Vorlagen, Import (0.9);
   * dazu, was Erweiterungen anmelden (`sideGroups`, etwa „Bausteine“), und für Administratoren die Einstellungen.
   */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'projekte', label: t('projekte.nav.projects'), href: '/projekte', icon: FolderKanban },
        { id: 'aufgaben', label: t('projekte.nav.mine'), href: '/projekte/aufgaben', icon: ListTodo },
        { id: 'vorlagen', label: t('projekte.nav.templates'), href: '/projekte/vorlagen', icon: LayoutTemplate },
        { id: 'import', label: t('projekte.nav.import'), href: '/projekte/import', icon: FileUp }
      ]
    },
    ...modules.sideGroups('projekte'),
    ...($currentUser?.is_staff
      ? [{ items: [{ id: 'einstellungen', label: t('projekte.nav.settings'), href: '/projekte/einstellungen', icon: Settings }] }]
      : [])
  ]);
  /** Die Seite einer Erweiterung (`/projekte/<name>`) - ihr Eintrag in der Seitenleiste hat ihren Namen als `id`. */
  const extensionIds = $derived(modules.sideGroups('projekte').flatMap((g) => g.items.map((i) => i.id)));
  const activeId = $derived(
    extensionIds.find((id) => page.url.pathname.startsWith(`/projekte/${id}`)) ??
    (page.url.pathname.startsWith('/projekte/einstellungen')
      ? 'einstellungen'
      : page.url.pathname.startsWith('/projekte/aufgaben')
      ? 'aufgaben'
      : page.url.pathname.startsWith('/projekte/vorlagen')
        ? 'vorlagen'
        : page.url.pathname.startsWith('/projekte/import')
          ? 'import'
          : 'projekte')
  );
</script>

<AppSidebarLayout title={t('projekte.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
