<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { parseMarkup } from '#modules/scripts/frontend/lib/scriptMarkup.ts';

  /**
   * A passage as it reads.
   *
   * The same notation `ScriptTextPreview` explains, but without the box and
   * the legend around it - this is for reading the script, not for learning
   * what the markers mean. Stage directions stay visibly apart from the
   * words, because on the page they are also two different things.
   */
  interface Props {
    text: string;
    /** Shown when the passage has no text yet. */
    placeholder?: string;
  }

  let { text, placeholder = t('scripts.msg.nochKeinText') }: Props = $props();

  let segments = $derived(parseMarkup(text));
  let empty = $derived(!text.trim());
</script>

{#if empty}
  <p class="text-sm italic text-muted-foreground">{placeholder}</p>
{:else}
  <p class="whitespace-pre-wrap text-sm leading-relaxed">{#each segments as segment, index (index)}{#if segment.kind === 'note'}<span
        class="mx-0.5 rounded bg-muted px-1.5 py-0.5 text-xs text-muted-foreground"
        title={t('scripts.ui.regieanweisungWirdNichtMitgesprochen')}
        >{segment.text.replace(/^#\s*/, '').replace(/\s*#$/, '').trim()}</span
      >{:else if segment.kind === 'slot'}<span
        class="rounded bg-primary/10 px-1 text-primary underline decoration-dotted underline-offset-4"
        title={t('scripts.ui.platzhalterWirdFreiGefuellt')}
        >{segment.text}</span
      >{:else}{segment.text}{/if}{/each}</p>
{/if}
