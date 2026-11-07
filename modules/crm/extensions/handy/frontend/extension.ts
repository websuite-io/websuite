import { Smartphone } from '@lucide/svelte';
import { modules } from '#core/shell/registry.svelte.ts';
import type { SideGroup } from '#core/shell/sideList.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { de, en } from './messages';

/**
 * Handy-Liste - eine Erweiterung des CRM: die Organisationen in offenen Status als schlanke Liste fürs Handy
 * (`/crm/handy`), mit Anruf-Knopf. Ihren Eintrag in der Seitenleiste des CRM bringt sie selbst mit.
 */
function handyGroups(): SideGroup[] {
  return [{ items: [{ id: 'handy', label: t('crm.handy.nav'), href: '/crm/handy', icon: Smartphone }] }];
}

export function register(): void {
  modules.register({
    id: 'crm.handy',
    label: 'Handy-Liste',
    description: 'crm.handy.description',
    icon: 'Phone',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    pages: ['/crm/handy'],
    sideGroups: { crm: handyGroups },
    messages: { de, en }
  });
}
