<script lang="ts">
  import { Input } from '#core/design/ui/input/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { CUSTOM_FIELD_LIMITS, fieldLabel, type CustomField } from '#core/api/customFields.ts';
  import ReferencePicker from './ReferencePicker.svelte';

  /** Ein Eingabefeld je Art eines Zusatzfelds - die Grenzen wie am Server. */
  interface Props {
    id: string;
    field: CustomField;
    value: unknown;
    /** Die benennenden Spalten der Zieltabelle - nur für Verweise. */
    targetColumns?: string[];
  }

  let { id, field, value = $bindable(), targetColumns = [] }: Props = $props();

  let maxLength = $derived(
    field.options.max_length ?? (field.kind === 'longtext' ? CUSTOM_FIELD_LIMITS.longtext : CUSTOM_FIELD_LIMITS.defaultText)
  );
  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

{#if field.kind === 'longtext'}
  <Textarea {id} rows={4} maxlength={maxLength} bind:value={value as string} />
{:else if field.kind === 'number'}
  <Input {id} type="number" inputmode="decimal" step="any" min={field.options.min} max={field.options.max} bind:value={value as number} />
{:else if field.kind === 'date'}
  <Input {id} type="date" bind:value={value as string} />
{:else if field.kind === 'choice'}
  <select {id} class={selectClass} bind:value>
    <option value={null}>{field.required ? t('customFields.choice.pick') : t('customFields.choice.none')}</option>
    {#each field.options.choices ?? [] as choice (choice.value)}
      <option value={choice.value}>{fieldLabel(choice, language.locale)}</option>
    {/each}
  </select>
{:else if field.kind === 'boolean'}
  <div class="flex h-9 items-center">
    <Switch {id} checked={value === true} onCheckedChange={(checked: boolean) => (value = checked)} />
  </div>
{:else if field.kind === 'reference'}
  <ReferencePicker {id} table={field.options.target ?? ''} columns={targetColumns} required={field.required} bind:value={value as string | null} />
{:else}
  <Input {id} maxlength={maxLength} bind:value={value as string} />
{/if}
