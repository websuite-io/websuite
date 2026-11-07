<!--
  Die Karte „Ihr Ansprechpartner“ (Kunden-Portal 0.5) - im Portal unten in der Seitenleiste (am Handy
  am Ende der Seite), in den Einstellungen und an der Organisation im CRM als Vorschau. Ein Kasten
  (`rounded-md border bg-muted/40 p-3`), kompakt: Foto oder Initialen, Name, Rolle, Telefon, E-Mail,
  Knopf „WhatsApp“. Die Links baut der Server; hier gehen sie durch `safeHref` (`lib/contact.ts`).
-->
<script lang="ts">
  import * as Avatar from '#core/design/ui/avatar/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Mail, MessageCircle, Phone } from '@lucide/svelte';
  import { contactLinks, initials } from '../lib/contact';
  import type { PortalContactCard } from '../types';

  let { contact, title = true }: { contact: PortalContactCard; title?: boolean } = $props();

  const links = $derived(contactLinks(contact.links));
</script>

<div class="space-y-3 rounded-md border bg-muted/40 p-3">
  {#if title}<h2 class="text-sm font-medium">{t('kundenportal.contact.title')}</h2>{/if}
  <div class="flex min-w-0 items-center gap-3">
    <Avatar.Root size="lg">
      {#if contact.photo}<Avatar.Image src={contact.photo} alt="" />{/if}
      <Avatar.Fallback class="bg-primary text-primary-foreground">{initials(contact.name)}</Avatar.Fallback>
    </Avatar.Root>
    <div class="min-w-0">
      <div class="truncate text-sm font-medium" title={contact.name}>{contact.name}</div>
      {#if contact.role}<div class="truncate text-xs text-muted-foreground" title={contact.role}>{contact.role}</div>{/if}
    </div>
  </div>
  {#if (links.tel && contact.phone) || (links.mailto && contact.email)}
    <div class="space-y-1 text-sm">
      {#if links.tel && contact.phone}
        <a href={links.tel} class="flex min-w-0 items-center gap-2 text-foreground underline-offset-2 hover:underline">
          <Phone size={14} class="shrink-0" /><span class="truncate">{contact.phone}</span>
        </a>
      {/if}
      {#if links.mailto && contact.email}
        <a href={links.mailto} class="flex min-w-0 items-center gap-2 text-foreground underline-offset-2 hover:underline">
          <Mail size={14} class="shrink-0" /><span class="truncate">{contact.email}</span>
        </a>
      {/if}
    </div>
  {/if}
  {#if links.whatsapp}
    <Button
      href={links.whatsapp}
      target="_blank"
      rel="noopener noreferrer"
      size="sm"
      class="w-full bg-success text-success-foreground no-underline hover:bg-success/90"
    >
      <MessageCircle />{t('kundenportal.contact.whatsapp')}
    </Button>
  {/if}
</div>
