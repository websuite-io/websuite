<script lang="ts">
  import { Plus, X } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { ToggleGroup, type ToggleOption } from '#core/design/ui/toggle-group/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { startSpec, type InsightType, type KindInfo, type Spec } from '../api';
  import FilterRows from './FilterRows.svelte';
  import StepEditor from './StepEditor.svelte';

  /**
   * Der Baukasten: Baustein wählen, dann was, wann, wie. Jede Änderung rechnet neu (die Seite
   * schickt `spec` an `/api/kpi/query`).
   */
  let { spec = $bindable(), kinds, people }: { spec: Spec; kinds: KindInfo[]; people: boolean } = $props();

  const TYPES: ToggleOption<InsightType>[] = (['timeseries', 'funnel', 'duration', 'frequency', 'rows'] as InsightType[]).map(
    (value) => ({ value, label: t(`kpi.type.${value}`), hint: t(`kpi.type.${value}.hint`) })
  );
  const select = 'h-9 w-full rounded-md border border-input bg-background px-2 text-sm';
  /** Die Felder der gewählten Arten - für Kennzahl, Aufteilen, Bedingungen. */
  const fields = $derived([...new Set(kinds.filter((k) => spec.kinds?.includes(k.kind)).flatMap((k) => k.fields))].sort());

  $effect(() => companies.ensure());

  function toggleKind(kind: string) {
    const now = spec.kinds ?? [];
    spec.kinds = now.includes(kind) ? now.filter((k) => k !== kind) : [...now, kind];
  }
</script>

<div class="space-y-4">
  <ToggleGroup label={t('kpi.type.timeseries')} options={TYPES} value={spec.type} onchange={(type) => (spec = startSpec(type, kinds))} />

  <div class="grid gap-3 sm:grid-cols-3">
    <div class="space-y-1.5">
      <label class="text-sm font-medium" for="kpi-days">{t('kpi.field.period')}</label>
      <select id="kpi-days" class={select} bind:value={spec.days}>
        {#each [1, 7, 30, 90, 365] as days (days)}<option value={days}>{t('kpi.period.days', { days })}</option>{/each}
      </select>
    </div>
    {#if spec.type === 'timeseries'}
      <div class="space-y-1.5">
        <label class="text-sm font-medium" for="kpi-interval">{t('kpi.field.interval')}</label>
        <select id="kpi-interval" class={select} bind:value={spec.interval}>
          {#each ['hour', 'day', 'week', 'month'] as interval (interval)}<option value={interval}>{t(`kpi.interval.${interval}`)}</option>{/each}
        </select>
      </div>
      <div class="space-y-1.5">
        <label class="text-sm font-medium" for="kpi-group">{t('kpi.field.groupBy')}</label>
        <select id="kpi-group" class={select} bind:value={spec.group_by}>
          <option value="">{t('kpi.group.none')}</option>
          <option value="kind">{t('kpi.group.kind')}</option>
          <option value="source">{t('kpi.group.source')}</option>
          {#if people}<option value="actor">{t('kpi.group.actor')}</option>{/if}
          {#if companies.several || spec.group_by === 'company'}<option value="company">{t('kpi.group.company')}</option>{/if}
          {#each fields as field (field)}<option value="prop:{field}">{field}</option>{/each}
        </select>
      </div>
    {/if}
    {#if spec.type === 'funnel'}
      <div class="space-y-1.5">
        <label class="text-sm font-medium" for="kpi-window">{t('kpi.field.window')}</label>
        <input id="kpi-window" type="number" min="1" class={select} bind:value={spec.window_days} />
      </div>
    {/if}
  </div>

  {#if spec.type === 'timeseries' || spec.type === 'frequency' || spec.type === 'rows'}
    <div class="space-y-1.5">
      <span class="text-sm font-medium">{t('kpi.field.kinds')}</span>
      <div class="flex flex-wrap gap-1.5">
        {#each kinds as kind (kind.kind)}
          {@const on = spec.kinds?.includes(kind.kind)}
          <Button variant={on ? 'secondary' : 'outline'} size="sm" class="font-mono text-xs" aria-pressed={on} onclick={() => toggleKind(kind.kind)}>
            {kind.kind}<span class="text-muted-foreground">· {kind.count}</span>
          </Button>
        {/each}
      </div>
    </div>
  {/if}

  {#if spec.type === 'timeseries'}
    <div class="grid gap-3 sm:grid-cols-2">
      <div class="space-y-1.5">
        <label class="text-sm font-medium" for="kpi-metric">{t('kpi.field.metric')}</label>
        <select id="kpi-metric" class={select} bind:value={spec.metric}>
          {#each ['count', 'sum', 'avg', 'min', 'max', 'unique'] as metric (metric)}<option value={metric}>{t(`kpi.metric.${metric}`)}</option>{/each}
        </select>
      </div>
      {#if spec.metric !== 'count'}
        <div class="space-y-1.5">
          <label class="text-sm font-medium" for="kpi-field">{t('kpi.field.of')}</label>
          <select id="kpi-field" class={select} bind:value={spec.field}>
            {#each fields as field (field)}<option value="prop:{field}">{field}</option>{/each}
          </select>
        </div>
      {/if}
    </div>
  {/if}

  {#if spec.type === 'frequency'}
    <div class="space-y-1.5 sm:max-w-xs">
      <label class="text-sm font-medium" for="kpi-case">{t('kpi.field.case')}</label>
      <select id="kpi-case" class={select} bind:value={spec.case}>
        <option value="subject">{t('kpi.case.subject')}</option>
        {#each fields as field (field)}<option value="prop:{field}">{field}</option>{/each}
      </select>
    </div>
  {/if}

  {#if spec.type === 'timeseries' || spec.type === 'frequency' || spec.type === 'rows'}
    <div class="space-y-1.5">
      <span class="text-sm font-medium">{t('kpi.field.filters')}</span>
      <FilterRows bind:filters={() => spec.filters ?? [], (v) => (spec.filters = v)} {fields} {people} />
    </div>
  {/if}

  {#if spec.type === 'funnel' && spec.steps}
    <div class="space-y-3">
      <span class="text-sm font-medium">{t('kpi.steps')}</span>
      {#each spec.steps as _, index (index)}
        <div class="rounded-md border bg-muted/40 p-3">
          <div class="mb-2 flex items-center justify-between">
            <span class="text-sm font-medium">{index + 1}.</span>
            {#if spec.steps.length > 2}
              <Hint text={t('kpi.step.remove')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('kpi.step.remove')} onclick={() => (spec.steps = spec.steps?.filter((_, i) => i !== index))}>
                  <X class="size-4" />
                </Button>
              </Hint>
            {/if}
          </div>
          <StepEditor bind:step={spec.steps[index]} {kinds} {people} withLabel />
        </div>
      {/each}
      <Button variant="ghost" size="sm" onclick={() => (spec.steps = [...(spec.steps ?? []), { kind: kinds[0]?.kind ?? '' }])}>
        <Plus class="size-4" />{t('kpi.step.add')}
      </Button>
    </div>
  {/if}

  {#if spec.type === 'duration' && spec.from && spec.to}
    <div class="grid gap-3 lg:grid-cols-2">
      <div class="space-y-2 rounded-md border bg-muted/40 p-3">
        <span class="text-sm font-medium">{t('kpi.field.from')}</span>
        <StepEditor bind:step={spec.from} {kinds} {people} />
      </div>
      <div class="space-y-2 rounded-md border bg-muted/40 p-3">
        <span class="text-sm font-medium">{t('kpi.field.to')}</span>
        <StepEditor bind:step={spec.to} {kinds} {people} />
      </div>
    </div>
  {/if}
</div>
