<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Mic, MicOff } from '@lucide/svelte';

  type Recognition = {
    readonly isSupported: boolean;
    readonly isListening: boolean;
    toggle: () => void;
  };

  interface Props {
    recognition: Recognition;
    size?: 'default' | 'sm' | 'lg' | 'icon';
    showLabel?: boolean;
    class?: string;
    /** Ausgelöst, wenn der Browser keine Spracheingabe kann - die Seite
     *  zeigt daraufhin die Erklärung. */
    onunavailable?: () => void;
  }

  let {
    recognition,
    size = 'sm',
    showLabel = false,
    class: className = '',
    onunavailable
  }: Props = $props();
</script>

{#if recognition.isSupported}
  <Button
    {size}
    variant="outline"
    class="{className} {recognition.isListening
      ? 'border-success-border bg-success-subtle text-success-subtle-foreground hover:bg-success-subtle/70'
      : ''}"
    onclick={() => recognition.toggle()}
    title={recognition.isListening ? t('scripts.ui.mikrofonStoppenStrgM') : t('scripts.ui.mikrofonStartenStrgM')}
  >
    {#if recognition.isListening}
      <MicOff size={size === 'lg' ? 20 : 16} class="animate-pulse" />
      {#if showLabel}{t('scripts.c.dictation.stop')}{/if}
    {:else}
      <Mic size={size === 'lg' ? 20 : 16} />
      {#if showLabel}{t('scripts.c.dictation.speak')}{/if}
    {/if}
  </Button>
{:else}
  <!--
    Firefox implements no part of the Web Speech API. The button looks inactive
    but is deliberately NOT `disabled`: a disabled button gets
    `pointer-events: none`, so it would swallow the click and the user would
    again be left with no feedback at all. Clicking raises `unavailable` and the
    page shows the explanation.
  -->
  <Button
    {size}
    variant="outline"
    class="{className} opacity-60 line-through decoration-1"
    onclick={() => onunavailable?.()}
  >
    <MicOff size={size === 'lg' ? 20 : 16} class="no-underline" />
    {#if showLabel}{t('scripts.c.dictation.speak')}{/if}
  </Button>
{/if}
