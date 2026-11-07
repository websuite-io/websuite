<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import { activeItemId, type SideGroup } from '#core/shell/sideList.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { BadgeCheck, Building2, CalendarClock, Copy, Puzzle, Settings, SlidersHorizontal, Target } from '@lucide/svelte';
  import { get } from 'svelte/store';
  import { countDueFollowUps } from '../lib/cleanData';
  import { icon } from '#core/shell/icons.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { db } from '#core/api/db.ts';
  import { SAVED_VIEWS, savedViewOf } from '../lib/organizationQuery';

  /** Die Seiten des CRM in der Seitenleiste - statt Reitern in der Kopfzeile. */
  let { children }: { children: Snippet } = $props();

  // Was Erweiterungen (und NocoDB) beitragen - `sideGroups` in ihrem Registry-Eintrag.
  const extra = $derived(modules.sideGroups('crm'));

  const pfad = $derived(page.url.pathname);
  const inSettings = $derived(pfad.startsWith('/crm/einstellungen'));
  const settingsItems = $derived([
    { id: 'einstellungen:allgemein', label: t('crm.settings.section.general'), href: '/crm/einstellungen', icon: SlidersHorizontal },
    ...($currentUser?.is_staff
      ? [
          { id: 'einstellungen:erweiterungen', label: t('crm.settings.section.extensions'), href: '/crm/einstellungen?bereich=erweiterungen', icon: Puzzle },
          ...modules.contributions('crm.settings').map((entry) => {
            const owner = modules.find(entry.id);
            return {
              id: `einstellungen:${entry.id}`,
              label: owner ? t(owner.label) : entry.id,
              href: `/crm/einstellungen?bereich=${encodeURIComponent(entry.id)}`,
              icon: icon(owner?.icon)
            };
          })
        ]
      : [])
  ]);

  // Die Zahlen der gespeicherten Filter „Leads“ und „Kunden“ - neu gezählt, wenn sich die Liste
  // ändert (Adresse unter /crm), damit eine Massenänderung gleich sichtbar wird.
  let counts = $state<Record<string, number | null>>({});
  async function count(statuses: readonly string[]): Promise<number | null> {
    const { count, error } = (await db
      .from('crm_organizations')
      .select('*', { count: 'exact', head: true })
      .in('status', [...statuses])
      .limit(1)) as { count?: number; error: unknown };
    return error ? null : (count ?? 0);
  }
  let counted = false; // bewusst nicht reaktiv - sonst zählte das Ergebnis sich selbst neu
  $effect(() => {
    void page.url.search;
    if (pfad !== '/crm' && counted) return;
    counted = true;
    void (async () => {
      const next: Record<string, number | null> = {};
      // Nacheinander: SQLite (Entwicklung, kleine Server) sperrt sonst.
      for (const view of SAVED_VIEWS) {
        // Ein zweiter Versuch, wenn die Datenbank gerade beschäftigt war (SQLite, Liste lädt zugleich).
        next[view.id] = (await count(view.statuses)) ?? (await new Promise((r) => setTimeout(r, 800)).then(() => count(view.statuses)));
      }
      // Was heute fällig ist (CRM 0.8) - meine offenen Wiedervorlagen bis heute Abend.
      const me = Number(get(currentUser)?.id);
      if (me) next.wiedervorlagen = await countDueFollowUps(me);
      counts = next;
    })();
  });

  const VIEW_ICONS = { leads: Target, kunden: BadgeCheck };

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'organisationen', label: t('crm.nav.organizations'), href: '/crm', icon: Building2 },
        // Gespeicherte Filter der einen Liste (CRM 0.7) - keine eigenen Seiten.
        ...SAVED_VIEWS.map((view) => ({
          id: view.id,
          label: t(view.labelKey),
          href: view.href,
          icon: VIEW_ICONS[view.id],
          count: counts[view.id] ?? null
        })),
        // Saubere Daten (CRM 0.8): nichts vergessen, keine Dubletten.
        { id: 'wiedervorlagen', label: t('crm.nav.followups'), href: '/crm/wiedervorlagen', icon: CalendarClock,
          count: counts.wiedervorlagen || null },
        { id: 'dubletten', label: t('crm.nav.duplicates'), href: '/crm/dubletten', icon: Copy }
      ]
    },
    ...extra,
    // In den Einstellungen: ihre Bereiche einzeln (gewünscht am 25.10.2026 - vorher stand alles
    // untereinander). Jede Erweiterung mit Einstellungen (Platz `crm.settings`) ist ein Bereich.
    inSettings
      ? { label: t('crm.nav.settings'), items: settingsItems }
      : { items: [{ id: 'einstellungen', label: t('crm.nav.settings'), href: '/crm/einstellungen', icon: Settings }] }
  ]);


  const activeId = $derived(
    activeItemId(extra, pfad) ??
    (inSettings
      ? `einstellungen:${page.url.searchParams.get('bereich') || 'allgemein'}`
      : pfad === '/crm'
        ? (savedViewOf(page.url.searchParams) ?? 'organisationen')
        : pfad.startsWith('/crm/wiedervorlagen')
          ? 'wiedervorlagen'
          : pfad.startsWith('/crm/dubletten')
            ? 'dubletten'
            : 'organisationen')
  );
  // Das Gespräch selbst braucht die ganze Breite - die Anrufansicht der Erweiterung „Anrufe“.
  const ohneLeiste = $derived(pfad.endsWith('/anruf') || pfad.startsWith('/crm/anrufen'));
</script>

{#if ohneLeiste}
  {@render children()}
{:else}
  <AppSidebarLayout title="CRM" {groups} {activeId}>
    {@render children()}
  </AppSidebarLayout>
{/if}
