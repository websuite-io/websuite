<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { parseMarkup } from '#modules/scripts/frontend/lib/scriptMarkup.ts';

  interface Props {
    text: string;
  }

  let { text }: Props = $props();

  let segments = $derived(parseMarkup(text));
  let hasMarkup = $derived(segments.some((segment) => segment.kind !== 'speech'));
</script>

<!--
  The notation is invisible in a textarea, so this shows what the exercise
  will actually do with it: grey is read but not said, dotted is filled in
  freely, plain black is what gets compared word for word. It only appears
  once a passage uses the notation - a plain script has nothing to explain.
-->
{#if hasMarkup}
  <div class="rounded-md border bg-muted/40 p-3">
    <p class="mb-1.5 text-xs font-medium text-muted-foreground">{t('scripts.ui.soWirdGeuebt')}</p>
    <p class="whitespace-pre-wrap text-sm leading-relaxed">{#each segments as segment, index (index)}{#if segment.kind === 'note'}<span
          class="mx-0.5 rounded bg-muted px-1.5 py-0.5 text-xs text-muted-foreground"
          >{segment.text.replace(/^#\s*/, '').replace(/\s*#$/, '').trim()}</span
        >{:else if segment.kind === 'slot'}<span
          class="rounded bg-primary/10 px-1 text-primary underline decoration-dotted underline-offset-4"
          >{segment.text}</span
        >{:else}{segment.text}{/if}{/each}</p>
    <p class="mt-2 text-xs text-muted-foreground">
      {t('scripts.edit.grey')} <code># … #</code> {t('scripts.ui.regieanweisungGepunktet')} <code>{'{…}'}</code> {t('scripts.ui.platzhalter')}
    </p>
  </div>
{/if}
