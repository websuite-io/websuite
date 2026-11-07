<script lang="ts">
  import { Plus, Trash2 } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { RULE_LIMITS, needsValue, opsFor, type Condition, type ConditionItem, type RuleOp } from '#core/api/customRules.ts';
  import { newItem, type RuleFieldOption } from './ruleOptions';

  /**
   * Eine Bedingung als Zeilen: Feld · Vergleich · Wert, darüber „alle“ oder „eine“ - Daten, kein
   * Code (`custom_rules.clean_condition` prüft am Server). Ohne Zeilen steht nur „+ Bedingung“ da.
   */
  interface Props {
    condition: Condition | undefined;
    options: RuleFieldOption[];
    /** Für die Kennungen der Eingaben - mehrere Editoren in einem Sheet. */
    id: string;
  }

  let { condition = $bindable(), options, id }: Props = $props();

  let items = $derived<ConditionItem[]>(condition?.items ?? []);
  const optionOf = (name: string) => options.find((o) => o.name === name);

  function update(next: ConditionItem[]) {
    condition = next.length ? { match: condition?.match ?? 'all', items: next } : undefined;
  }

  function add() {
    update([...items, newItem(options)]);
  }

  function change(index: number, patch: Partial<ConditionItem>) {
    update(items.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  }

  /** Ein anderes Feld: Vergleich und Wert passend zurücksetzen. */
  function setField(index: number, name: string) {
    const option = optionOf(name);
    const op = opsFor(option?.type ?? 'text').includes(items[index].op) ? items[index].op : 'eq';
    change(index, { field: name, op, value: option?.type === 'boolean' ? true : '' });
  }

  function setOp(index: number, op: RuleOp) {
    const patch: Partial<ConditionItem> = { op };
    if (!needsValue(op)) patch.value = undefined;
    change(index, patch);
  }

  function setValue(index: number, raw: string) {
    const option = optionOf(items[index].field);
    let value: string | number | boolean = raw;
    if (option?.type === 'number') value = raw === '' ? '' : Number(raw);
    if (option?.type === 'boolean') value = raw === 'true';
    change(index, { value });
  }

  const selectClass = 'h-9 w-full min-w-0 rounded-md border border-input bg-background px-2 text-sm';
</script>

{#if items.length}
  <div class="space-y-2 rounded-md border bg-muted/40 p-3">
    {#if items.length > 1}
      <select
        class="{selectClass} w-auto"
        aria-label={t('customFields.rules.match')}
        value={condition?.match ?? 'all'}
        onchange={(e) => (condition = { match: e.currentTarget.value as 'all' | 'any', items })}
      >
        <option value="all">{t('customFields.rules.match.all')}</option>
        <option value="any">{t('customFields.rules.match.any')}</option>
      </select>
    {/if}
    {#each items as item, index (index)}
      {@const option = optionOf(item.field)}
      <div class="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-2">
        <!-- Feld oben, Vergleich und Wert darunter - im schmalen Sheet bleibt so jeder Wert lesbar. -->
        <div class="grid gap-2">
          <select id="{id}-field-{index}" class={selectClass} aria-label={t('customFields.rules.field')} value={item.field}
                  onchange={(e) => setField(index, e.currentTarget.value)}>
            {#each options as entry (entry.name)}<option value={entry.name}>{entry.label}</option>{/each}
          </select>
          <div class="grid gap-2 {needsValue(item.op) ? 'grid-cols-[minmax(0,1fr)_minmax(0,2fr)]' : ''}">
            <select class={selectClass} aria-label={t('customFields.rules.op')} value={item.op}
                    onchange={(e) => setOp(index, e.currentTarget.value as RuleOp)}>
              {#each opsFor(option?.type ?? 'text') as op (op)}<option value={op}>{t(`customFields.rules.op.${op}`)}</option>{/each}
            </select>
            {#if needsValue(item.op)}
              {#if option?.choices}
                <select class={selectClass} aria-label={t('customFields.rules.value')} value={item.value ?? ''}
                        onchange={(e) => setValue(index, e.currentTarget.value)}>
                  <option value="" disabled>{t('customFields.choice.pick')}</option>
                  {#each option.choices as choice (choice.value)}<option value={choice.value}>{choice.label}</option>{/each}
                </select>
              {:else if option?.type === 'boolean'}
                <select class={selectClass} aria-label={t('customFields.rules.value')} value={String(item.value === true)}
                        onchange={(e) => setValue(index, e.currentTarget.value)}>
                  <option value="true">{t('customFields.yes')}</option>
                  <option value="false">{t('customFields.no')}</option>
                </select>
              {:else}
                <Input
                  type={option?.type === 'number' ? 'number' : option?.type === 'date' ? 'date' : 'text'}
                  step="any"
                  maxlength={RULE_LIMITS.conditionText}
                  aria-label={t('customFields.rules.value')}
                  value={item.value ?? ''}
                  oninput={(e) => setValue(index, e.currentTarget.value)}
                />
              {/if}
            {/if}
          </div>
        </div>
        <Hint text={t('customFields.rules.remove')}>
          <Button size="icon" variant="ghost" type="button" onclick={() => update(items.filter((_, i) => i !== index))}
                  aria-label={t('customFields.rules.remove')}><Trash2 size={16} /></Button>
        </Hint>
      </div>
    {/each}
  </div>
{/if}
{#if options.length}
  <Button size="sm" variant="ghost" type="button" onclick={add} disabled={items.length >= RULE_LIMITS.conditions}>
    <Plus size={14} />{t('customFields.rules.add')}
  </Button>
{/if}
