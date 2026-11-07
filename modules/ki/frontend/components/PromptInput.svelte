<script lang="ts">
  import { ArrowUp, Square } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { keyAction } from '../chatText';

  /**
   * Die Eingabe: Enter sendet, Shift+Enter macht eine neue Zeile. Solange eine Antwort kommt,
   * steht statt „Senden“ „Stopp“ da. Wächst mit dem Text, bis zu einer Höhe, dann scrollt sie.
   */
  let {
    busy,
    disabled = false,
    onsend,
    onstop,
    autofocus = false,
    focusKey = null,
    placeholder
  }: {
    busy: boolean;
    disabled?: boolean;
    onsend: (text: string) => void;
    onstop: () => void;
    autofocus?: boolean;
    /** Ändert sich das (eine neue Unterhaltung), steht der Cursor wieder in der Eingabe. */
    focusKey?: unknown;
    placeholder?: string;
  } = $props();

  let text = $state('');
  let field = $state<HTMLTextAreaElement | null>(null);

  $effect(() => {
    void focusKey;
    if (autofocus && field) field.focus();
  });

  function submit() {
    if (busy || disabled || !text.trim()) return;
    onsend(text);
    text = '';
  }

  function onkeydown(event: KeyboardEvent) {
    if (keyAction(event) === 'send') {
      event.preventDefault();
      submit();
    }
  }
</script>

<form
  class="flex items-end gap-1 rounded-lg border bg-card p-1.5 transition-colors focus-within:border-ring"
  onsubmit={(event) => {
    event.preventDefault();
    submit();
  }}
>
  <Textarea
    bind:ref={field}
    bind:value={text}
    {onkeydown}
    rows={1}
    {disabled}
    placeholder={placeholder ?? t('ki.input.placeholder')}
    aria-label={t('ki.input.label')}
    class="max-h-40 min-h-9 resize-none border-0 bg-transparent px-2 py-1.5 shadow-none focus-visible:ring-0 dark:bg-transparent"
  />
  {#if busy}
    <Hint text={t('ki.input.stop')} side="top">
      <Button type="button" variant="ghost" size="icon" onclick={onstop} aria-label={t('ki.input.stop')} class="shrink-0 pointer-coarse:size-11">
        <Square class="size-3.5 fill-current" />
      </Button>
    </Hint>
  {:else}
    <Hint text={t('ki.input.send')} side="top">
      <Button
        type="submit"
        variant="ghost"
        size="icon"
        disabled={disabled || !text.trim()}
        aria-label={t('ki.input.send')}
        class="shrink-0 text-primary hover:text-primary pointer-coarse:size-11"
      >
        <ArrowUp />
      </Button>
    </Hint>
  {/if}
</form>
