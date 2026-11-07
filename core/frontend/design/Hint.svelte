<script lang="ts">
  import type { Snippet } from 'svelte';
  import * as Tooltip from '#core/design/ui/tooltip/index.ts';

  /**
   * Sagt, was ein Bedienelement ist - aber erst, wenn danach gefragt wird.
   *
   * Der Browser bringt mit `title` etwas Ähnliches mit, nur lässt sich daran
   * weder die Verzögerung noch die Darstellung einstellen, und auf
   * Tastaturfokus erscheint es gar nicht. Beides brauchen wir hier: in der
   * Sprechübung sind die Beschriftungen aus der Oberfläche verschwunden, also
   * muss der Ersatz verlässlich sein.
   *
   * 600 ms ist bewusst gewählt: kurz genug, dass es nicht kaputt wirkt, lang
   * genug, dass beim Überfahren einer Knopfreihe nicht drei Kästen
   * nacheinander aufblitzen.
   *
   * Unter der Haube steckt seit der Umstellung die Registry-Komponente - die
   * bringt Ausweichen am Bildschirmrand, Portal und die Tastaturregeln mit,
   * die hier vorher von Hand nachgebaut waren. Diese Hülle bleibt trotzdem:
   * `<Hint text="…">` an fünfzehn Stellen ist lesbarer als viermal
   * `Tooltip.Provider / Root / Trigger / Content`, und die Verzögerung steht
   * so an einem Ort statt in jedem Aufruf.
   */
  interface Props {
    text: string;
    delay?: number;
    /** Zum Ausrichten, wenn unten kein Platz ist. */
    side?: 'bottom' | 'top' | 'left' | 'right';
    children: Snippet;
  }

  let { text, delay = 600, side = 'bottom', children }: Props = $props();

  /**
   * Der Auslöser ist ein `<span>`, kein `<button>` - fast immer steckt ein Knopf darin, und Knopf
   * in Knopf ist ungültig (Screenreader lesen ihn doppelt, die Tastatur hält zweimal). Bringt der
   * Inhalt selbst etwas Bedienbares mit, nimmt der `span` keinen Fokus und horcht auf `focusin`
   * des Inhalts; sonst (ein Statuspunkt) ist er selbst mit der Tastatur erreichbar.
   */
  let trigger = $state<HTMLElement | null>(null);
  let inner = $state(false);
  $effect(() => {
    inner = Boolean(trigger?.querySelector('button, a[href], input, select, textarea, [tabindex]'));
  });
</script>

{#if text}
  <Tooltip.Provider delayDuration={delay}>
    <Tooltip.Root>
      <Tooltip.Trigger>
        {#snippet child({ props })}
          {@const { tabindex, onfocus, onblur, disabled: _disabled, ...rest } = props}
          <!-- Fokussierbar nur ohne bedienbaren Inhalt (ein Statuspunkt): so erreicht die Tastatur
               den Hinweis trotzdem - wie vorher mit dem Knopf als Auslöser. -->
          <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
          <span
            bind:this={trigger}
            {...rest}
            class="inline-flex"
            tabindex={inner ? undefined : (tabindex as number | undefined)}
            onfocusin={onfocus as (event: FocusEvent) => void}
            onfocusout={onblur as (event: FocusEvent) => void}
          >
            {@render children()}
          </span>
        {/snippet}
      </Tooltip.Trigger>
      <Tooltip.Content {side} class="max-w-64 [overflow-wrap:anywhere]">
        {text}
      </Tooltip.Content>
    </Tooltip.Root>
  </Tooltip.Provider>
{:else}
  {@render children()}
{/if}
