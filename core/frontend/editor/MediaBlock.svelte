<script lang="ts">
  /**
   * Ein Medienblock im Editor (Bild, Video, Audio, Datei). Leer: Kasten zum Wählen oder Hineinziehen einer
   * Datei. Mit Datei: Vorschau, beim Bild der Alt-Text, beim Video Untertitel. Hochgeladen wird über die Ablage
   * des Moduls (`MediaAdapter`) - das macht der Editor (`onfile`), hier nur die Bedienung.
   */
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#design/Hint.svelte';
  import InfoHint from '#design/InfoHint.svelte';
  import { Button } from '#design/ui/button/index.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { Label } from '#design/ui/label/index.ts';
  import * as Attachment from '#design/ui/attachment/index.ts';
  import { icon } from '#core/shell/icons.ts';
  import { Captions, File as FileIcon, RefreshCw } from '@lucide/svelte';
  import type { RegisteredBlock } from './blocks.ts';
  import type { MediaAdapter } from './media.ts';
  import { LIMITS, type Block } from './schema.ts';

  interface Props {
    block: Block;
    def: RegisteredBlock;
    media: MediaAdapter;
    /** Wird gerade eine Datei für diesen Block hochgeladen? */
    uploading: boolean;
    /** Eine Datei für `key` (`media`, beim Video auch `captions`) hochladen. */
    onfile: (file: File, key: string) => void;
    onattrs: (attrs: Record<string, unknown>) => void;
    /** Tasten auf dem Block selbst (löschen, verschieben, weiter) - nicht in seinen Feldern. */
    onboxkey: (event: KeyboardEvent) => void;
  }

  let { block, def, media, uploading, onfile, onattrs, onboxkey }: Props = $props();

  const attrs = $derived(block.attrs ?? {});
  const src = $derived(typeof attrs.media === 'string' && attrs.media ? media.url(attrs.media) : '');
  const Icon = $derived(icon(def.icon));
  let picker = $state<HTMLInputElement | null>(null);
  let pickKey = $state('media');
  let over = $state(false);

  function pick(key: string) {
    pickKey = key;
    if (picker) {
      picker.accept = key === 'captions' ? '.vtt,text/vtt' : (def.accept ?? '');
      picker.value = '';
      picker.click();
    }
  }

  function onpicked(event: Event) {
    const file = (event.currentTarget as HTMLInputElement).files?.[0];
    if (file) onfile(file, pickKey);
  }

  function hasFiles(event: DragEvent) {
    return Boolean(event.dataTransfer?.types.includes('Files'));
  }

  function ondragover(event: DragEvent) {
    if (!hasFiles(event)) return;
    event.preventDefault();
    event.stopPropagation();
    over = true;
  }

  function ondrop(event: DragEvent) {
    if (!hasFiles(event)) return;
    event.preventDefault();
    event.stopPropagation();
    over = false;
    const file = event.dataTransfer?.files[0];
    if (file) onfile(file, 'media');
  }
</script>

<!-- Der Block nimmt den Fokus, damit Tasten (löschen, verschieben, weiter) ihn erreichen. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
  data-focus
  data-media={block.type}
  tabindex="0"
  role="group"
  aria-label={t(def.title)}
  class="rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
  onkeydown={(event) => event.target === event.currentTarget && onboxkey(event)}
>
  {#if !src}
    <div
      role="presentation"
      class="flex flex-col items-center gap-2 rounded-md border border-dashed p-4 text-center text-sm text-muted-foreground {over ? 'border-primary bg-primary/5' : 'bg-card'}"
      {ondragover}
      ondragleave={() => (over = false)}
      {ondrop}
    >
      <Icon class="size-6" />
      {#if uploading}
        <span aria-live="polite">{t('editor.uploading')}</span>
      {:else}
        <Button variant="outline" size="sm" onclick={() => pick('media')}>{t('editor.chooseFile', { block: t(def.title) })}</Button>
        <span class="text-xs">{t('editor.orDrop')}</span>
      {/if}
    </div>
  {:else}
    <div class="space-y-1.5">
      {#if block.type === 'image'}
        <img {src} alt={String(attrs.alt ?? '')} class="max-h-96 max-w-full rounded-md border" />
      {:else if block.type === 'video'}
        <!-- svelte-ignore a11y_media_has_caption -->
        <video {src} controls preload="metadata" class="max-h-96 max-w-full rounded-md border">
          {#if typeof attrs.captions === 'string' && attrs.captions}<track kind="captions" src={media.url(attrs.captions)} default />{/if}
        </video>
      {:else if block.type === 'audio'}
        <audio {src} controls preload="metadata" class="w-full"></audio>
      {:else}
        <Attachment.Root size="sm" class="max-w-full">
          <Attachment.Media variant="icon"><FileIcon /></Attachment.Media>
          <Attachment.Content>
            <Attachment.Title class="max-w-64 truncate">{String(attrs.name || t('editor.block.file'))}</Attachment.Title>
          </Attachment.Content>
        </Attachment.Root>
      {/if}

      <div class="flex flex-wrap items-center gap-2">
        {#if block.type === 'image'}
          <div class="min-w-48 flex-1 space-y-1.5">
            <Label for="alt-{block.id}" class="flex items-center gap-1 text-xs">
              {t('editor.alt')}<InfoHint text={t('editor.altHint')} />
            </Label>
            <Input
              id="alt-{block.id}"
              class="h-8 text-xs"
              maxlength={LIMITS.alt}
              placeholder={t('editor.altPlaceholder')}
              value={String(attrs.alt ?? '')}
              oninput={(event: Event) => onattrs({ ...attrs, alt: (event.currentTarget as HTMLInputElement).value })}
            />
          </div>
        {/if}
        {#if block.type === 'video'}
          <Button variant="ghost" size="sm" disabled={uploading} onclick={() => pick('captions')}>
            <Captions />{attrs.captions ? t('editor.captionsReplace') : t('editor.captionsAdd')}
          </Button>
        {/if}
        <Hint text={t('editor.replace')}>
          <Button variant="ghost" size="icon-xs" class="self-end" aria-label={t('editor.replace')} disabled={uploading} onclick={() => pick('media')}>
            <RefreshCw />
          </Button>
        </Hint>
        {#if uploading}<span class="text-xs text-muted-foreground" aria-live="polite">{t('editor.uploading')}</span>{/if}
      </div>
    </div>
  {/if}
  <input bind:this={picker} type="file" class="hidden" tabindex="-1" aria-hidden="true" onchange={onpicked} />
</div>
