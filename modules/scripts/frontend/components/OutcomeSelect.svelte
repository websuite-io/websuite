<script lang="ts">
  import * as Select from '#core/design/ui/select/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { OUTCOMES, outcomeLabelKey } from '#modules/scripts/frontend/lib/outcomes.ts';

  /**
   * Die Bedeutung beim Anruf auswählen - an einem Abschnitt oder an einer
   * Antwort (Skript 0.11). Nur das Feld; Label und Erklärung setzt, wer es
   * einbaut, weil eine Antwortzeile keinen Platz für ein Label hat.
   *
   * `''` heißt keine Bedeutung. bits-ui kann mit einem leeren Wert nicht als
   * Eintrag umgehen, deshalb steht dafür intern `NONE`.
   */
  interface Props {
    value: string | null | undefined;
    onchange: (value: string) => void;
    id?: string;
    ariaLabel?: string;
    size?: 'sm' | 'default';
    class?: string;
  }

  let { value, onchange, id, ariaLabel, size = 'default', class: className = '' }: Props = $props();

  const NONE = '__none__';

  let current = $derived(value || NONE);
  let labelKey = $derived(outcomeLabelKey(value));
  // Ein Schlüssel, den der Editor nicht anbietet (über MCP gesetzt, oder aus
  // einer neueren Fassung): sichtbar lassen statt still auf „keine" zu kippen.
  let unknown = $derived(!!value && !labelKey);
  let shown = $derived(
    labelKey ? t(labelKey) : unknown ? t('scripts.outcome.unknown', { value: value ?? '' }) : t('scripts.outcome.none')
  );
</script>

<Select.Root
  type="single"
  value={current}
  onValueChange={(next) => onchange(next === NONE ? '' : next)}
>
  {#snippet children()}
    <Select.Trigger {id} {size} aria-label={ariaLabel} class="w-full {className}">
      {#snippet children()}<span class={value ? '' : 'text-muted-foreground'}>{shown}</span>{/snippet}
    </Select.Trigger>
    <Select.Content>
      {#snippet children()}
        <Select.Item value={NONE} label={t('scripts.outcome.none')} />
        {#each OUTCOMES as outcome (outcome.value)}
          <Select.Item value={outcome.value} label={t(outcome.labelKey)} />
        {/each}
        {#if unknown && value}
          <Select.Item value={value} label={t('scripts.outcome.unknown', { value })} />
        {/if}
      {/snippet}
    </Select.Content>
  {/snippet}
</Select.Root>
