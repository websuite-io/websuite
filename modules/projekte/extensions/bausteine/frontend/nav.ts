import { Blocks } from '@lucide/svelte';
import type { SideGroup } from '#core/shell/sideList.ts';
import { t } from '#core/i18n/i18n.svelte.ts';

/** „Bausteine“ in der Seitenleiste der Projekte - als `sideGroups` angemeldet; ist die Erweiterung aus, fehlt der Eintrag. */
export function assetGroups(): SideGroup[] {
  return [{ items: [{ id: 'bausteine', label: t('projekte.bausteine.title'), href: '/projekte/bausteine', icon: Blocks }] }];
}
