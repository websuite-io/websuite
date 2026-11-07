<script lang="ts">
  import { Paperclip, X } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Dateien zum Anhängen wählen: ein Symbolknopf, darunter die gewählten Dateien zum Entfernen.
   * Hochgeladen wird vom Aufrufer, wenn er speichert (`bind:files`). `maxBytes` prüft die Grösse
   * schon hier, damit niemand 50 MB schickt und erst danach den Fehler sieht - die Grenze gilt am Server.
   */
  let {
    files = $bindable([]),
    maxBytes = 20 * 1024 * 1024,
    maxFiles = 10,
    disabled = false,
    ontoolarge
  }: {
    files?: File[];
    maxBytes?: number;
    maxFiles?: number;
    disabled?: boolean;
    /** Eine Datei war zu gross oder zu viele - der Aufrufer zeigt die Meldung. */
    ontoolarge?: (message: string) => void;
  } = $props();

  let input = $state<HTMLInputElement | null>(null);

  function picked(event: Event) {
    const chosen = Array.from((event.currentTarget as HTMLInputElement).files ?? []);
    const fitting = chosen.filter((file) => file.size <= maxBytes && file.size > 0);
    if (fitting.length < chosen.length) {
      ontoolarge?.(t('ui.files.tooLarge', { size: Math.round(maxBytes / (1024 * 1024)) }));
    }
    const next = [...files, ...fitting];
    if (next.length > maxFiles) ontoolarge?.(t('ui.files.tooMany', { count: maxFiles }));
    files = next.slice(0, maxFiles);
    if (input) input.value = '';
  }
</script>

<input bind:this={input} type="file" multiple class="hidden" onchange={picked} />
<Hint text={t('ui.files.attach')}>
  <Button variant="ghost" size="icon" type="button" {disabled} onclick={() => input?.click()} aria-label={t('ui.files.attach')}>
    <Paperclip size={16} />
  </Button>
</Hint>

{#snippet chosen()}
  {#if files.length}
    <div class="flex w-full flex-wrap gap-2">
      {#each files as file, index (file.name + index)}
        <Attachment.Root size="xs" state="idle">
          <Attachment.Content>
            <Attachment.Title class="max-w-40 truncate">{file.name}</Attachment.Title>
          </Attachment.Content>
          <Attachment.Actions>
            <Attachment.Action
              onclick={() => (files = files.filter((_, i) => i !== index))}
              aria-label={t('ui.files.remove', { name: file.name })}
            >
              <X />
            </Attachment.Action>
          </Attachment.Actions>
        </Attachment.Root>
      {/each}
    </div>
  {/if}
{/snippet}
{@render chosen()}
