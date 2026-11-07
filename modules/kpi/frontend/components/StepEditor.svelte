<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { KindInfo, Step } from '../api';
  import FilterRows from './FilterRows.svelte';

  /** Ein Schritt (Trichter) oder ein Ende (Liegezeit): Art, woran der Vorgang erkannt wird, Bedingungen. */
  let { step = $bindable(), kinds, people, withLabel = false }: { step: Step; kinds: KindInfo[]; people: boolean; withLabel?: boolean } = $props();

  const uid = $props.id();
  const fields = $derived(kinds.find((k) => k.kind === step.kind)?.fields ?? []);
  const select = 'h-9 w-full rounded-md border border-input bg-background px-2 text-sm';
</script>

<div class="space-y-3">
  <div class="grid gap-3 sm:grid-cols-2">
    <div class="space-y-1.5">
      <label class="text-sm font-medium" for="art-{uid}">{t('kpi.field.kinds')}</label>
      <select id="art-{uid}" class={select} bind:value={step.kind}>
        {#each kinds as kind (kind.kind)}<option value={kind.kind}>{kind.kind}</option>{/each}
      </select>
    </div>
    <div class="space-y-1.5">
      <label class="text-sm font-medium" for="fall-{uid}">{t('kpi.field.case')}</label>
      <select id="fall-{uid}" class={select} value={step.case ?? 'subject'} onchange={(e) => (step.case = e.currentTarget.value)}>
        <option value="subject">{t('kpi.case.subject')}</option>
        {#each fields as field (field)}<option value="prop:{field}">{field}</option>{/each}
      </select>
    </div>
  </div>
  {#if withLabel}
    <div class="space-y-1.5">
      <label class="block text-sm font-medium" for="name-{uid}">{t('kpi.step.label')}</label>
      <input id="name-{uid}" class="{select} max-w-xs" bind:value={step.label} placeholder={step.kind} />
    </div>
  {/if}
  <FilterRows bind:filters={() => step.filters ?? [], (v) => (step.filters = v)} {fields} {people} />
</div>
