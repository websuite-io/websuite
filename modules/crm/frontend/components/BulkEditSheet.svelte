<script lang="ts">
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import type { CustomField } from '#core/api/customFields.ts';

  /**
   * Ein Feld für alle ausgewählten Organisationen setzen (CRM 0.8, Massenänderung): Quelle, Art,
   * Branche, Ort, Land - und jedes Zusatzfeld (auch Auswahl- und Ja/Nein-Felder, die als Tags dienen).
   * Leer gelassen leert es das Feld. Geschrieben wird über `/api/db` mit denselben Prüfungen.
   */
  let {
    open = $bindable(),
    count,
    customFields = [],
    onapply
  }: {
    open: boolean;
    count: number;
    customFields?: CustomField[];
    onapply: (patch: Record<string, unknown>, label: string) => Promise<void>;
  } = $props();

  const FIXED = [
    { key: 'source', label: 'crm.field.source' },
    { key: 'kind', label: 'crm.field.kind' },
    { key: 'industry', label: 'crm.field.industry' },
    { key: 'city', label: 'crm.field.city' },
    { key: 'country', label: 'crm.field.country' }
  ];

  let field = $state('source');
  let value = $state('');
  let saving = $state(false);

  $effect(() => {
    if (open) {
      field = 'source';
      value = '';
    }
  });

  let custom = $derived(customFields.find((f) => f.name === field) ?? null);
  const label = (f: CustomField) => (language.locale.startsWith('en') && f.label_en ? f.label_en : f.label_de);
  let choices = $derived(custom?.kind === 'choice' ? (custom.options?.choices ?? []) : []);
  let fieldLabel = $derived(custom ? label(custom) : t(FIXED.find((f) => f.key === field)?.label ?? field));

  function typed(): unknown {
    if (!custom) return value.trim();
    if (value === '') return null;
    if (custom.kind === 'number') return Number(value.replace(',', '.'));
    if (custom.kind === 'boolean') return value === 'true';
    return value;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    try {
      await onapply({ [field]: typed() }, t('crm.bulk.fieldSet', { field: fieldLabel }));
      open = false;
    } finally {
      saving = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{t('crm.bulk.title', { count })}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="space-y-1.5">
        <Label for="bulk-field">{t('crm.bulk.field')}</Label>
        <select id="bulk-field" class={selectClass} bind:value={field} onchange={() => (value = '')}>
          {#each FIXED as f (f.key)}<option value={f.key}>{t(f.label)}</option>{/each}
          {#if customFields.length}
            <optgroup label={t('crm.bulk.customFields')}>
              {#each customFields as f (f.name)}<option value={f.name}>{label(f)}</option>{/each}
            </optgroup>
          {/if}
        </select>
      </div>
      <div class="space-y-1.5">
        <Label for="bulk-value">{t('crm.bulk.value')}</Label>
        {#if custom?.kind === 'choice'}
          <select id="bulk-value" class={selectClass} bind:value>
            <option value="">{t('crm.bulk.empty')}</option>
            {#each choices as choice (choice.value)}<option value={choice.value}>{language.locale.startsWith('en') && choice.label_en ? choice.label_en : choice.label_de}</option>{/each}
          </select>
        {:else if custom?.kind === 'boolean'}
          <select id="bulk-value" class={selectClass} bind:value>
            <option value="">{t('crm.bulk.empty')}</option>
            <option value="true">{t('customFields.yes')}</option>
            <option value="false">{t('customFields.no')}</option>
          </select>
        {:else}
          <Input id="bulk-value" type={custom?.kind === 'number' ? 'number' : custom?.kind === 'date' ? 'date' : 'text'} bind:value placeholder={t('crm.bulk.empty')} />
        {/if}
      </div>
      <div class="flex gap-2">
        <Button type="submit" disabled={saving}>{t('crm.bulk.apply', { count })}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
