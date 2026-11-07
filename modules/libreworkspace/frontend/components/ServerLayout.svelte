<script lang="ts">
  import { onMount, type Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { loadInfo } from '../lib/api';
  import { serverGroups } from '../lib/adminNav';

  /** Die App „Server“ mit ihrer Seitenleiste - statt Reitern in der Kopfzeile. */
  let { children }: { children: Snippet } = $props();

  let info = $state<{ is_staff: boolean; portal_url: string } | null>(null);
  onMount(async () => {
    try {
      info = await loadInfo();
    } catch {
      // Ohne Verbindung bleiben Apps und Aufgaben; die Seiten sagen selbst, was fehlt.
    }
  });

  // Seiten der Erweiterungen (Terminal, Protokoll - Server 0.1.5) in der ersten Gruppe nach den eigenen,
  // nur für Administratoren - eine eigene Gruppe „System“ gäbe es sonst doppelt (Verwaltung).
  const groups = $derived.by(() => {
    const own = serverGroups(info?.is_staff ?? false, info?.portal_url ?? '');
    if (!info?.is_staff || !own.length) return own;
    const extra = modules.sideGroups('libreworkspace').flatMap((g) => g.items);
    const first = own[0].items;
    const at = first.findIndex((item) => item.id === 'einstellungen');
    const items = at < 0 ? [...first, ...extra] : [...first.slice(0, at), ...extra, ...first.slice(at)];
    return [{ ...own[0], items }, ...own.slice(1)];
  });
  const pfad = $derived(page.url.pathname);
  const activeId = $derived(
    pfad.startsWith('/libreworkspace/verwaltung')
      ? (page.url.searchParams.get('bereich') ?? 'apps/installed')
      : pfad.startsWith('/libreworkspace/aufgaben')
        ? 'aufgaben'
        : pfad.startsWith('/libreworkspace/gesundheit')
          ? 'gesundheit'
          : pfad.startsWith('/libreworkspace/einstellungen')
            ? 'einstellungen'
            : pfad.startsWith('/libreworkspace/terminal')
              ? 'terminal'
              : pfad.startsWith('/libreworkspace/protokoll')
                ? 'protokoll'
                : 'apps'
  );
  // Eine App als Seite (ohne Desktop) braucht die ganze Breite.
  const ohneLeiste = $derived(pfad.startsWith('/libreworkspace/app/'));
</script>

{#if ohneLeiste}
  {@render children()}
{:else}
  <AppSidebarLayout title="Server" {groups} {activeId}>
    {@render children()}
  </AppSidebarLayout>
{/if}
