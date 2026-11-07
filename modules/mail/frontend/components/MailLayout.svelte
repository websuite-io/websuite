<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { Inbox, Mailbox as MailboxIcon, Settings, Tags } from '@lucide/svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { mailboxes } from '../lib/mailboxes.svelte';

  /** Die Seiten von Mail in der Seitenleiste: Eingang, je Postfach, Verwaltung. */
  let { children }: { children: Snippet } = $props();

  $effect(() => {
    void mailboxes.ensure();
  });

  const groups: SideGroup[] = $derived([
    {
      items: [
        { id: 'inbox', label: t('mail.nav.inbox'), href: '/mail', icon: Inbox },
        { id: 'unassigned', label: t('mail.nav.unassigned'), href: '/mail?ansicht=offen', icon: Tags }
      ]
    },
    ...(mailboxes.list.length > 1
      ? [
          {
            label: t('mail.nav.mailboxes'),
            items: mailboxes.list.map((box) => ({ id: `box-${box.id}`, label: box.label, href: `/mail?postfach=${box.id}`, icon: MailboxIcon }))
          }
        ]
      : []),
    ...modules.sideGroups('mail'),
    {
      items: [
        ...($currentUser?.is_staff ? [{ id: 'manage', label: t('mail.nav.manage'), href: '/mail/postfaecher', icon: MailboxIcon }] : []),
        { id: 'settings', label: t('mail.nav.settings'), href: '/mail/einstellungen', icon: Settings }
      ]
    }
  ]);

  const activeId = $derived.by(() => {
    const path = page.url.pathname;
    if (path.startsWith('/mail/einstellungen')) return 'settings';
    if (path.startsWith('/mail/postfaecher')) return 'manage';
    if (path.startsWith('/mail/thread')) return null;
    const box = page.url.searchParams.get('postfach');
    if (box) return `box-${box}`;
    return page.url.searchParams.get('ansicht') === 'offen' ? 'unassigned' : 'inbox';
  });
</script>

<AppSidebarLayout title={t('mail.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
