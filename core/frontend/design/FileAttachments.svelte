<script lang="ts">
  import { Download, File, FileText, Trash2 } from '@lucide/svelte';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Angehängte Dateien als Liste (`ui/attachment`): Bilder mit Vorschau, PDF und andere mit Symbol.
   * Ein Klick öffnet die Datei (Bilder und PDF im Browser, anderes als Download), daneben laden und -
   * wenn `onremove` - entfernen. Wer welche Dateien sieht, entscheidet der Server; hier nur die Anzeige.
   */
  export interface ShownFile {
    id: string;
    name: string;
    size: number;
    content_type: string;
    url: string;
  }

  let { files, onremove }: { files: ShownFile[]; onremove?: (file: ShownFile) => void } = $props();

  const isImage = (file: ShownFile) => file.content_type.startsWith('image/');
  const join = (url: string, query: string) => url + (url.includes('?') ? '&' : '?') + query;

  function size(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }
</script>

{#if files.length}
  <div class="flex flex-wrap gap-2">
    {#each files as file (file.id)}
      <Attachment.Root size="sm" class="max-w-full">
        <Attachment.Media variant={isImage(file) ? 'image' : 'icon'}>
          {#if isImage(file)}
            <img src={file.url} alt="" class="size-full object-cover" loading="lazy" />
          {:else if file.content_type === 'application/pdf'}
            <FileText />
          {:else}
            <File />
          {/if}
        </Attachment.Media>
        <Attachment.Content>
          <Attachment.Title class="max-w-48 truncate">{file.name}</Attachment.Title>
          <Attachment.Description>{size(file.size)}</Attachment.Description>
        </Attachment.Content>
        <Attachment.Trigger aria-label={t('ui.files.open', { name: file.name })}>
          {#snippet child({ props })}
            <a href={file.url} target="_blank" rel="noopener" {...props}></a>
          {/snippet}
        </Attachment.Trigger>
        <Attachment.Actions class="relative z-10">
          <Attachment.Action href={join(file.url, 'download=true')} aria-label={t('ui.files.download', { name: file.name })}>
            <Download />
          </Attachment.Action>
          {#if onremove}
            <Attachment.Action onclick={() => onremove(file)} aria-label={t('ui.files.remove', { name: file.name })}>
              <Trash2 />
            </Attachment.Action>
          {/if}
        </Attachment.Actions>
      </Attachment.Root>
    {/each}
  </div>
{/if}
