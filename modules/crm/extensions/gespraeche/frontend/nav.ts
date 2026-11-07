import { MessagesSquare } from '@lucide/svelte';
import type { SideGroup } from '#core/shell/sideList.ts';
import { t } from '#core/i18n/i18n.svelte.ts';

/** „Gespräche“ in der Seitenleiste des CRM - als `sideGroups` angemeldet; ist die Erweiterung aus, fehlt der Eintrag. */
export function conversationGroups(): SideGroup[] {
  return [{ items: [{ id: 'gespraeche', label: t('crm.gespraeche.all'), href: '/crm/gespraeche', icon: MessagesSquare }] }];
}
