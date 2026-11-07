<script lang="ts">
  import { toast } from 'svelte-sonner';
  import Hint from '#core/design/Hint.svelte';
  import * as ContextMenu from '#core/design/ui/context-menu/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { cn } from '#core/design/utils.ts';
  import { formatNumber } from '#core/design/numbers.ts';

  /**
   * Eine Nummer, wie man sie liest (Core 1.3.8): mit Strichen zwischen den Gliedern (`O3305-PR1-T1`),
   * dezent (`text-muted-foreground`, `tabular-nums`). Ein Klick kopiert die Nummer ohne Striche
   * (`O3305PR1T1`, so wie sie gespeichert ist), ebenso das Kontextmenü „Nummer kopieren“. Steht die Nummer
   * in einem Link oder einer Zeile, die selbst öffnet, `copy={false}`: dann gehört der Klick dem Link,
   * kopiert wird nur über das Kontextmenü. Regel: `numbers.ts`.
   */
  interface Props {
    value: string | null | undefined;
    /** Kopiert ein Klick? Aus in Links und anklickbaren Zeilen. */
    copy?: boolean;
    class?: string;
  }

  let { value, copy = true, class: className = '' }: Props = $props();

  const full = $derived((value ?? '').trim());
  const shown = $derived(formatNumber(full));

  async function copyFull(event?: Event) {
    event?.preventDefault();
    event?.stopPropagation();
    try {
      await navigator.clipboard.writeText(full);
      toast.success(t('records.number.copied', { number: full }));
    } catch {
      toast.error(t('records.number.copyFailed'));
    }
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key === 'Enter' || event.key === ' ') void copyFull(event);
  }
</script>

{#if full}
  <ContextMenu.Root>
    <ContextMenu.Trigger>
      {#snippet child({ props })}
        <span {...props} class={cn('inline-flex', props.class as string)}>
          {#if copy}
            <Hint text={t('records.number.copy')}>
              <span
                role="button"
                tabindex="0"
                aria-label={t('records.number.copyLabel', { number: shown })}
                class={cn('cursor-copy whitespace-nowrap tabular-nums text-muted-foreground hover:text-foreground', className)}
                onclick={copyFull}
                {onkeydown}>{shown}</span>
            </Hint>
          {:else}
            <span class={cn('whitespace-nowrap tabular-nums text-muted-foreground', className)}>{shown}</span>
          {/if}
        </span>
      {/snippet}
    </ContextMenu.Trigger>
    <ContextMenu.Content>
      <ContextMenu.Item onSelect={() => copyFull()}>{t('records.number.copy')}</ContextMenu.Item>
    </ContextMenu.Content>
  </ContextMenu.Root>
{/if}
