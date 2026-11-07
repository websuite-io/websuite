<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Plus, Trash2 } from '@lucide/svelte';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import {
    CUSTOM_FIELD_KINDS,
    CUSTOM_FIELD_LIMITS,
    NAME_PATTERN,
    createCustomField,
    updateCustomField,
    type CustomField,
    type CustomFieldChoice,
    type CustomFieldDraft,
    type CustomFieldKind,
    type CustomFieldRules,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import { FORMULA_FUNCTIONS, RuleError, RULE_LIMITS, compileFormula, type RuleType } from '#core/api/customRules.ts';
  import { fieldName, slug } from './slug';
  import ConditionEditor from './ConditionEditor.svelte';
  import { conditionReady, packCondition, ruleFieldOptions } from './ruleOptions';

  /**
   * Ein Zusatzfeld anlegen oder bearbeiten. Tabelle, Name und Art stehen nach dem Anlegen fest
   * (daran hängen Werte, Filter und Anpassungspakete) - beim Bearbeiten sind sie nur zu sehen.
   *
   * Darunter die Regeln ohne Code (Stufe 3): „Sichtbar wenn“, „Pflicht wenn“ (Bedingungen als
   * Zeilen) und „Berechnet“ (ein Ausdruck, gelesen vom eigenen Parser - nie `eval`). Geprüft wird
   * am Server; hier nur, damit man den Fehler gleich sieht.
   */
  interface Props {
    open: boolean;
    table: CustomFieldTable;
    /** Alle anpassbaren Tabellen - Ziele für Verweise. */
    tables: CustomFieldTable[];
    field: CustomField | null;
    onsaved: () => void;
  }

  let { open = $bindable(), table, tables, field, onsaved }: Props = $props();

  let draft = $state<CustomFieldDraft>(empty());
  let nameTouched = $state(false);
  let saving = $state(false);

  function empty(): CustomFieldDraft {
    return { table: '', name: '', label_de: '', label_en: '', kind: 'text', required: false, in_list: false, options: {}, rules: {} };
  }

  let rules = $state<CustomFieldRules>({});

  $effect(() => {
    if (!open) return;
    draft = field
      ? { ...field, options: JSON.parse(JSON.stringify(field.options ?? {})) }
      : { ...empty(), table: table.name };
    rules = JSON.parse(JSON.stringify(field?.rules ?? {}));
    nameTouched = Boolean(field);
  });

  /** Was Bedingungen nennen dürfen: freigegebene Spalten und die anderen Felder der Tabelle. */
  let conditionOptions = $derived(ruleFieldOptions(table, t, language.locale, field?.name ?? draft.name));
  /** Was ein Ausdruck lesen darf: dasselbe ohne berechnete Felder und ohne Ja/Nein. */
  let formulaOptions = $derived(conditionOptions.filter((o) => !o.computed && o.type !== 'boolean'));
  let computable = $derived(['number', 'date', 'text', 'longtext'].includes(draft.kind));
  const RESULT: Record<string, RuleType> = { number: 'number', date: 'date', text: 'text', longtext: 'text' };

  /** Der Fehler im Ausdruck - als Satz, oder leer. */
  let formulaError = $derived.by(() => {
    const source = (rules.formula ?? '').trim();
    if (!source || !computable) return '';
    try {
      const types = Object.fromEntries(formulaOptions.map((o) => [o.name, o.type]));
      const node = compileFormula(source, types);
      if (node.type !== RESULT[draft.kind]) return t('customFields.formula.error.result', { expected: t(`customFields.formula.type.${RESULT[draft.kind]}`) });
      return '';
    } catch (e) {
      const error = e instanceof RuleError ? e : new RuleError('syntax');
      return t(`customFields.formula.error.${error.code}`, error.params);
    }
  });

  function insertField(name: string) {
    const current = rules.formula ?? '';
    rules.formula = current && !/[\s(,]$/.test(current) ? `${current} ${name}` : `${current}${name}`;
  }

  // Der Name folgt der Bezeichnung, bis man ihn selbst ändert.
  $effect(() => {
    if (!field && !nameTouched) draft.name = fieldName(draft.label_de);
  });

  let choices = $derived<CustomFieldChoice[]>(draft.options.choices ?? []);
  let nameValid = $derived(NAME_PATTERN.test(draft.name));
  let ready = $derived(
    Boolean(draft.label_de.trim()) &&
      nameValid &&
      (draft.kind !== 'choice' || (choices.length > 0 && choices.every((c) => c.value && c.label_de.trim()))) &&
      (draft.kind !== 'reference' || Boolean(draft.options.target)) &&
      conditionReady(rules.visible_if) &&
      conditionReady(rules.required_if) &&
      !formulaError
  );

  function setKind(kind: CustomFieldKind) {
    draft.kind = kind;
    draft.options = kind === 'choice' ? { choices: [{ value: '', label_de: '', label_en: '' }] } : {};
  }

  function addChoice() {
    draft.options = { ...draft.options, choices: [...choices, { value: '', label_de: '', label_en: '' }] };
  }

  function removeChoice(index: number) {
    draft.options = { ...draft.options, choices: choices.filter((_, i) => i !== index) };
  }

  /** Die Werte, die schon gespeichert sind - an ihnen hängen Daten, sie bleiben, wie sie sind. */
  let stored = $derived(new Set((field?.options.choices ?? []).map((c) => c.value)));

  /** Der Wert einer neuen Möglichkeit folgt ihrer Bezeichnung (`Sehr gut` → `sehr_gut`). */
  function choiceLabelChanged(choice: CustomFieldChoice) {
    if (stored.has(choice.value)) return;
    let value = slug(choice.label_de, 40) || 'option';
    const taken = new Set(choices.filter((c) => c !== choice).map((c) => c.value));
    for (let n = 2; taken.has(value); n++) value = `${slug(choice.label_de, 36) || 'option'}_${n}`;
    choice.value = value;
  }

  function numberOption(key: 'min' | 'max' | 'max_length', raw: string) {
    const options = { ...draft.options };
    if (raw === '') delete options[key];
    else options[key] = Number(raw);
    draft.options = options;
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!ready) return;
    saving = true;
    try {
      const packed: CustomFieldRules = {};
      const visible = packCondition(rules.visible_if);
      const required = packCondition(rules.required_if);
      const formula = computable ? (rules.formula ?? '').trim() : '';
      if (visible) packed.visible_if = visible;
      if (formula) packed.formula = formula;
      else if (required) packed.required_if = required;
      const body = {
        ...draft,
        required: formula ? false : draft.required,
        rules: packed,
        label_de: draft.label_de.trim(),
        label_en: draft.label_en.trim()
      };
      if (field) await updateCustomField(field.id, body);
      else await createCustomField(body);
      toast.success(t(field ? 'customFields.saved' : 'customFields.created', { name: body.label_de }));
      open = false;
      onsaved();
    } catch (e) {
      toast.error(t('customFields.notSaved'), { description: (e as Error).message });
    } finally {
      saving = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm disabled:opacity-60';
  let targets = $derived(tables);
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{field ? t('customFields.edit.title') : t('customFields.create.title')}</Sheet.Title>
      <Sheet.Description>{t(table.label)}</Sheet.Description>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="space-y-1.5">
        <Label for="cf-label-de">{t('customFields.label.de')}</Label>
        <Input id="cf-label-de" bind:value={draft.label_de} maxlength={CUSTOM_FIELD_LIMITS.label} required />
      </div>
      <div class="space-y-1.5">
        <Label for="cf-label-en">{t('customFields.label.en')}</Label>
        <Input id="cf-label-en" bind:value={draft.label_en} maxlength={CUSTOM_FIELD_LIMITS.label} />
      </div>
      <div class="space-y-1.5">
        <Label for="cf-name" class="inline-flex items-center gap-1.5">{t('customFields.name')}<InfoHint text={t('customFields.name.hint')} /></Label>
        <Input
          id="cf-name"
          class="font-mono"
          bind:value={draft.name}
          disabled={Boolean(field)}
          maxlength={40}
          aria-invalid={draft.name !== '' && !nameValid}
          oninput={() => (nameTouched = true)}
        />
        {#if draft.name !== '' && !nameValid}<p class="text-xs text-destructive">{t('customFields.name.invalid')}</p>{/if}
      </div>
      <div class="space-y-1.5">
        <Label for="cf-kind">{t('customFields.kind')}</Label>
        <select id="cf-kind" class={selectClass} value={draft.kind} disabled={Boolean(field)}
                onchange={(e) => setKind(e.currentTarget.value as CustomFieldKind)}>
          {#each CUSTOM_FIELD_KINDS as kind (kind)}<option value={kind}>{t(`customFields.kind.${kind}`)}</option>{/each}
        </select>
      </div>

      {#if draft.kind === 'text' || draft.kind === 'longtext'}
        <div class="space-y-1.5">
          <Label for="cf-max-length">{t('customFields.maxLength')}</Label>
          <Input id="cf-max-length" type="number" min={1} max={draft.kind === 'text' ? CUSTOM_FIELD_LIMITS.text : CUSTOM_FIELD_LIMITS.longtext}
                 placeholder={String(draft.kind === 'text' ? CUSTOM_FIELD_LIMITS.defaultText : CUSTOM_FIELD_LIMITS.longtext)}
                 value={draft.options.max_length ?? ''} oninput={(e) => numberOption('max_length', e.currentTarget.value)} />
        </div>
      {:else if draft.kind === 'number'}
        <div class="grid grid-cols-2 gap-2">
          <div class="space-y-1.5">
            <Label for="cf-min">{t('customFields.min')}</Label>
            <Input id="cf-min" type="number" step="any" value={draft.options.min ?? ''} oninput={(e) => numberOption('min', e.currentTarget.value)} />
          </div>
          <div class="space-y-1.5">
            <Label for="cf-max">{t('customFields.max')}</Label>
            <Input id="cf-max" type="number" step="any" value={draft.options.max ?? ''} oninput={(e) => numberOption('max', e.currentTarget.value)} />
          </div>
        </div>
      {:else if draft.kind === 'choice'}
        <div class="space-y-1.5">
          <Label class="inline-flex items-center gap-1.5">{t('customFields.choices')}<InfoHint text={t('customFields.choices.hint')} /></Label>
          <ul class="space-y-2">
            {#each choices as choice, index (index)}
              <li class="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] items-center gap-2">
                <Input bind:value={choice.label_de} placeholder={t('customFields.label.de')} aria-label={t('customFields.label.de')}
                       maxlength={80} oninput={() => choiceLabelChanged(choice)} />
                <Input bind:value={choice.label_en} placeholder={t('customFields.label.en')} aria-label={t('customFields.label.en')} maxlength={80} />
                <Hint text={t('customFields.choices.remove')}>
                  <Button size="icon" variant="ghost" type="button" disabled={choices.length < 2} onclick={() => removeChoice(index)}
                          aria-label={t('customFields.choices.remove')}><Trash2 size={16} /></Button>
                </Hint>
              </li>
            {/each}
          </ul>
          <Button size="sm" variant="ghost" type="button" onclick={addChoice} disabled={choices.length >= CUSTOM_FIELD_LIMITS.choices}>
            <Plus size={14} />{t('customFields.choices.add')}
          </Button>
        </div>
      {:else if draft.kind === 'reference'}
        <div class="space-y-1.5">
          <Label for="cf-target">{t('customFields.target')}</Label>
          <select id="cf-target" class={selectClass} value={draft.options.target ?? ''} disabled={Boolean(field)}
                  onchange={(e) => (draft.options = { target: e.currentTarget.value })}>
            <option value="" disabled>{t('customFields.target.pick')}</option>
            {#each targets as target (target.name)}<option value={target.name}>{t(target.label)}</option>{/each}
          </select>
        </div>
      {/if}

      {#if !rules.formula?.trim()}
        <div class="flex items-center justify-between gap-2">
          <Label for="cf-required" class="inline-flex items-center gap-1.5">{t('customFields.required')}<InfoHint text={t('customFields.required.hint')} /></Label>
          <Switch id="cf-required" checked={draft.required} onCheckedChange={(v: boolean) => (draft.required = v)} />
        </div>
      {/if}
      <div class="flex items-center justify-between gap-2">
        <Label for="cf-in-list" class="inline-flex items-center gap-1.5">{t('customFields.inList')}<InfoHint text={t('customFields.inList.hint')} /></Label>
        <Switch id="cf-in-list" checked={draft.in_list} onCheckedChange={(v: boolean) => (draft.in_list = v)} />
      </div>

      <section class="space-y-2 border-t pt-4">
        <h3 class="flex items-center gap-1.5 text-sm font-medium">{t('customFields.rules.visibleIf')}<InfoHint text={t('customFields.rules.visibleIf.hint')} /></h3>
        <ConditionEditor id="cf-visible" bind:condition={rules.visible_if} options={conditionOptions} />
      </section>
      {#if !rules.formula?.trim()}
        <section class="space-y-2 border-t pt-4">
          <h3 class="flex items-center gap-1.5 text-sm font-medium">{t('customFields.rules.requiredIf')}<InfoHint text={t('customFields.rules.requiredIf.hint')} /></h3>
          <ConditionEditor id="cf-required-if" bind:condition={rules.required_if} options={conditionOptions} />
        </section>
      {/if}
      {#if computable}
        <section class="space-y-2 border-t pt-4">
          <Label for="cf-formula" class="flex items-center gap-1.5 text-sm font-medium">
            {t('customFields.formula')}<InfoHint text={t('customFields.formula.hint', { functions: FORMULA_FUNCTIONS.join(', ') })} />
          </Label>
          <Input id="cf-formula" class="font-mono" bind:value={rules.formula} maxlength={RULE_LIMITS.formula}
                 aria-invalid={Boolean(formulaError)} />
          {#if formulaError}<p class="text-xs text-destructive">{formulaError}</p>{/if}
          {#if formulaOptions.length}
            <select class={selectClass} aria-label={t('customFields.formula.insert')} value=""
                    onchange={(e) => { insertField(e.currentTarget.value); e.currentTarget.value = ''; }}>
              <option value="" disabled>{t('customFields.formula.insert')}</option>
              {#each formulaOptions as option (option.name)}<option value={option.name}>{option.label} ({option.name})</option>{/each}
            </select>
          {/if}
        </section>
      {/if}

      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !ready}>{saving ? t('customFields.saving') : t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
