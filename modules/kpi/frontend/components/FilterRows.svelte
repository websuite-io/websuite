<script lang="ts">
  import { Plus, X } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { Filter, Op } from '../api';

  /** „Nur wenn …“: Bedingungen auf Felder der Ereignisse, alle müssen gelten. */
  let { filters = $bindable([]), fields, people }: { filters?: Filter[]; fields: string[]; people: boolean } = $props();

  const OPS: Op[] = ['eq', 'neq', 'contains', 'gt', 'lt', 'exists'];
  const keys = $derived([...fields.map((f) => `prop:${f}`), 'source', ...(people ? ['actor'] : [])]);
  const select = 'h-9 rounded-md border border-input bg-background px-2 text-sm';

  function name(key: string): string {
    return key.startsWith('prop:') ? key.slice(5) : t(`kpi.group.${key}`);
  }
</script>

<div class="space-y-2">
  {#each filters as filter, index (index)}
    <div class="flex flex-wrap items-center gap-2">
      <select class={select} bind:value={filter.key} aria-label={t('kpi.field.filters')}>
        {#each keys as key (key)}<option value={key}>{name(key)}</option>{/each}
      </select>
      <select class={select} bind:value={filter.op} aria-label={t('kpi.field.filters')}>
        {#each OPS as op (op)}<option value={op}>{t(`kpi.op.${op}`)}</option>{/each}
      </select>
      {#if filter.op !== 'exists'}
        <Input class="h-9 w-40" bind:value={filter.value} aria-label={t('kpi.col.value')} />
      {/if}
      <Hint text={t('kpi.filter.remove')}>
        <Button variant="ghost" size="icon-sm" aria-label={t('kpi.filter.remove')} onclick={() => (filters = filters.filter((_, i) => i !== index))}>
          <X class="size-4" />
        </Button>
      </Hint>
    </div>
  {/each}
  <Button
    variant="ghost"
    size="sm"
    disabled={!keys.length}
    onclick={() => (filters = [...filters, { key: keys[0], op: 'eq', value: '' }])}
  >
    <Plus class="size-4" />{t('kpi.filter.add')}
  </Button>
</div>
