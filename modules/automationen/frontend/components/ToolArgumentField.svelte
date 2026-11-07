<script lang="ts">
  import { untrack } from 'svelte';
  import { Plus, X } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadToolOptions, type RuleArgument, type ToolOption, type ToolProperty } from '../lib/rules';

  /**
   * Ein Argument eines Werkzeugs in einer Regel. Text mit Vorschlägen (`x-options`, etwa die
   * DocTypes einer Frappe-Instanz), Auswahl (`enum`) oder - bei Typ `object` - Zeilen Feld → Wert.
   * Platzhalter `{feld}` sind überall erlaubt; die Vorschläge sind nur Hilfe, keine Pflicht.
   */
  let {
    name,
    schema,
    required = false,
    value,
    args,
    onchange
  }: {
    name: string;
    schema: ToolProperty;
    required?: boolean;
    value: RuleArgument | undefined;
    args: Record<string, RuleArgument>;
    onchange: (value: RuleArgument) => void;
  } = $props();

  const SELECT = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
  const id = $derived(`rule-arg-${name}`);
  const listId = $derived(`rule-arg-${name}-options`);

  let options = $state<ToolOption[]>([]);
  /** Die Adresse der Vorschläge mit eingesetzten Argumenten - ändert sie sich, wird neu geladen. */
  let optionsFor = $derived(
    schema['x-options']
      ? schema['x-options'].replace(/\{(\w+)\}/g, (_, key: string) => (typeof args[key] === 'string' ? (args[key] as string) : ''))
      : ''
  );

  $effect(() => {
    const template = schema['x-options'];
    void optionsFor;
    if (!template) return;
    let stale = false;
    const current = untrack(() => $state.snapshot(args) as Record<string, RuleArgument>);
    loadToolOptions(template, current)
      .then((found) => {
        if (!stale) options = found;
      })
      .catch(() => {
        if (!stale) options = [];
      });
    return () => {
      stale = true;
    };
  });

  let rows = $derived(
    schema.type === 'object' && value && typeof value === 'object' ? Object.entries(value) : ([] as [string, string][])
  );

  function setRow(index: number, key: string, text: string) {
    const next = rows.map(([k, v], i) => (i === index ? [key, text] : [k, v]) as [string, string]);
    onchange(Object.fromEntries(next));
  }

  function addRow() {
    const used = new Set(rows.map(([key]) => key));
    const key = options.find((option) => !used.has(option.value))?.value ?? '';
    onchange(Object.fromEntries([...rows, [key, '']]));
  }

  function removeRow(index: number) {
    onchange(Object.fromEntries(rows.filter((_, i) => i !== index)));
  }
</script>

<div class="space-y-1.5">
  <div class="flex items-center gap-1.5">
    <Label for={id}>{name}{required ? ' *' : ''}</Label>
    {#if schema.description}<InfoHint text={schema.description} />{/if}
  </div>
  {#if schema.enum}
    <select {id} class={SELECT} value={typeof value === 'string' ? value : ''} onchange={(e) => onchange(e.currentTarget.value)}>
      <option value="">–</option>
      {#each schema.enum as option (option)}<option value={option}>{option}</option>{/each}
    </select>
  {:else if schema.type === 'object'}
    <div class="space-y-2" {id}>
      {#each rows as [key, text], index (index)}
        <div class="flex items-center gap-2">
          <Input
            value={key}
            list={options.length ? listId : undefined}
            placeholder={t('automationen.rules.field')}
            aria-label={t('automationen.rules.field')}
            oninput={(e) => setRow(index, e.currentTarget.value, text)}
          />
          <Input value={text} aria-label={t('automationen.rules.value')} oninput={(e) => setRow(index, key, e.currentTarget.value)} />
          <Hint text={t('common.delete')}>
            <Button variant="ghost" size="icon" aria-label={t('common.delete')} onclick={() => removeRow(index)}>
              <X size={16} />
            </Button>
          </Hint>
        </div>
      {/each}
      <Button variant="ghost" size="sm" onclick={addRow}>
        <Plus size={16} class="mr-1" />{t('automationen.rules.addField')}
      </Button>
    </div>
  {:else}
    <Input
      {id}
      value={typeof value === 'string' ? value : ''}
      list={options.length ? listId : undefined}
      oninput={(e) => onchange(e.currentTarget.value)}
    />
  {/if}
  {#if options.length}
    <datalist id={listId}>
      {#each options as option (option.value)}<option value={option.value}>{option.detail ? `${option.label} · ${option.detail}` : option.label}</option>{/each}
    </datalist>
  {/if}
</div>
