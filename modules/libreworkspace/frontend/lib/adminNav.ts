import { t } from '#core/i18n/i18n.svelte.ts';
import type { LucideIcon } from '@lucide/svelte';
import {
  AppWindow,
  Archive,
  FolderOpen,
  HeartPulse,
  LayoutGrid,
  ListChecks,
  Settings,
  PanelBottom,
  Store,
  Tags,
  Upload,
  Users,
  UsersRound
} from '@lucide/svelte';
import type { SideGroup, SideItem } from '#core/shell/sideList.ts';
import { ADMIN_AREAS } from '#modules/libreworkspace/frontend/ws/admin/structure.ts';

/**
 * Die Seitenleiste der App „Server“: Apps, Gesundheit und Aufgaben für alle, darunter die
 * Verwaltung für Administratoren, gegliedert wie in `admin/structure.ts`.
 *
 * Ein Bereich steht hier, wenn das Modul ihn selbst kann (`BUILT_IN`). Kann es
 * ihn noch nicht, führt er ins Portal von Libre Workspace (neuer Tab, ↗) - und
 * fehlt ganz, wenn das Portal keine Adresse hat oder dort nichts Passendes ist.
 */

/** Bereiche der Verwaltung, die das Modul selbst zeichnet. */
export const BUILT_IN = new Set([
  'apps/installed',
  'dashboard/tiles',
  'dashboard/footer',
  'apps/store',
  'users/users',
  'users/groups',
  'system-administration/backups'
]);

const ICONS: Record<string, LucideIcon> = {
  'dashboard/tiles': LayoutGrid,
  'dashboard/footer': PanelBottom,
  'apps/installed': AppWindow,
  'apps/store': Store,
  'users/users': Users,
  'users/groups': UsersRound,
  'users/tags': Tags,
  'system-administration/backups': Archive,
  'system-administration/data-transfer': Upload,
  'system-administration/file-explorer': FolderOpen
};

export function adminHref(key: string): string {
  return `/libreworkspace/verwaltung?bereich=${key}`;
}

export function serverGroups(staff: boolean, portalUrl: string): SideGroup[] {
  const groups: SideGroup[] = [
    {
      items: [
        { id: 'apps', label: t('libreworkspace.nav.apps'), href: '/libreworkspace', icon: AppWindow },
        { id: 'gesundheit', label: t('libreworkspace.nav.health'), href: '/libreworkspace/gesundheit', icon: HeartPulse },
        { id: 'aufgaben', label: t('libreworkspace.nav.tasks'), href: '/libreworkspace/aufgaben', icon: ListChecks }
      ]
    }
  ];
  if (!staff) return groups;
  groups[0].items.push({ id: 'einstellungen', label: t('libreworkspace.nav.settings'), href: '/libreworkspace/einstellungen', icon: Settings });
  for (const area of ADMIN_AREAS) {
    const items: SideItem[] = [];
    for (const item of area.items) {
      const key = `${area.id}/${item.id}`;
      const icon = ICONS[key] ?? LayoutGrid;
      if (BUILT_IN.has(key)) items.push({ id: key, label: t(item.label), href: adminHref(key), icon });
      else if (item.legacy && portalUrl)
        items.push({ id: key, label: t(item.label), href: `${portalUrl}${item.legacy.path}`, icon, external: true });
    }
    if (items.length) groups.push({ label: t(area.label), items });
  }
  return groups;
}
