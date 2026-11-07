<!--
  Eine Liste von Dokumenten (`ui/attachment`) - im Portal und an der Organisation im CRM. Ein Klick
  öffnet (Bilder und PDF im Browser, alles andere lädt herunter); daneben Herunterladen und, wo
  erlaubt, Löschen.
-->
<script lang="ts">
  import { Download, FileText, Image, Trash2 } from '@lucide/svelte';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { formatSize, type PortalDocument } from './documents';

  let {
    documents,
    url,
    deletable = () => false,
    ondelete,
    team = false
  }: {
    documents: PortalDocument[];
    url: (id: string, download?: boolean) => string;
    deletable?: (document: PortalDocument) => boolean;
    ondelete?: (document: PortalDocument) => void;
    team?: boolean;
  } = $props();

  function line(document: PortalDocument): string {
    const parts = [formatSize(document.size, language.locale), new Date(document.created_at).toLocaleDateString(language.locale)];
    if (document.from_customer) parts.push(t(team ? 'kundenportal.dokumente.fromCustomerTeam' : 'kundenportal.dokumente.fromCustomer'));
    if (document.admins_only) parts.push(t('kundenportal.dokumente.adminsOnly'));
    return parts.join(' · ');
  }
</script>

<div class="grid gap-2">
  {#each documents as document (document.id)}
    <Attachment.Root size="sm" class="w-full">
      <Attachment.Media variant="icon">
        {#if document.content_type.startsWith('image/')}<Image />{:else}<FileText />{/if}
      </Attachment.Media>
      <Attachment.Content class="min-w-0 flex-1">
        <Attachment.Title class="truncate">{document.title}</Attachment.Title>
        <Attachment.Description class="truncate">{line(document)}</Attachment.Description>
      </Attachment.Content>
      <Attachment.Trigger aria-label={t('kundenportal.dokumente.open', { name: document.title })}>
        {#snippet child({ props })}
          <a {...props} href={url(document.id)} target="_blank" rel="noopener noreferrer"></a>
        {/snippet}
      </Attachment.Trigger>
      <Attachment.Actions class="relative z-10">
        <Attachment.Action href={url(document.id, true)} download={document.name} aria-label={t('kundenportal.dokumente.download', { name: document.title })}>
          <Download />
        </Attachment.Action>
        {#if ondelete && deletable(document)}
          <Attachment.Action onclick={() => ondelete(document)} aria-label={t('kundenportal.dokumente.delete', { name: document.title })}>
            <Trash2 />
          </Attachment.Action>
        {/if}
      </Attachment.Actions>
    </Attachment.Root>
  {/each}
</div>
