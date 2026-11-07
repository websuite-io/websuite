<script lang="ts">
  import { untrack } from 'svelte';
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { ICON_NAMES } from '#core/shell/registry.ts';
  import { fieldLabel, type CustomField } from '#core/api/customFields.ts';
  import {
    PREFIX_PATTERN,
    TABLE_NAME_MAX,
    TABLE_NAME_PATTERN,
    createCustomTable,
    tableName,
    updateCustomTable,
    type CustomTableDraft,
    type CustomTableInfo
  } from '#core/api/customTables.ts';
  import GroupAccess from './GroupAccess.svelte';
  import { companies } from '#core/shell/companies.svelte.ts';

  /**
   * Eine eigene Tabelle anlegen oder bearbeiten: Bezeichnungen, technischer Name (fest nach dem
   * Anlegen), Symbol, Vorsilbe des Nummernkreises, benennendes Feld, wer lesen und schreiben darf,
   * ob sie im App-Menü steht. Geprüft wird am Server (`custom_tables.clean_definition`).
   */
  interface Props {
    open: boolean;
    table: CustomTableInfo | null;
    /** Die Felder der Tabelle - für das benennende Feld. */
    fields: CustomField[];
    /** Die Gruppen von Einstellungen → Gruppen. */
    groups: string[];
    onsaved: (table: CustomTableInfo) => void;
  }

  let { open = $bindable(), table, fields, groups, onsaved }: Props = $props();

  function empty(): CustomTableDraft {
    return {
      name: '', label_de: '', label_en: '', plural_de: '', plural_en: '', icon: 'Database', prefix: '', title_field: '',
      read_groups: ['*'], write_groups: ['*'], in_menu: true, per_company: false
    };
  }

  let draft = $state<CustomTableDraft>(empty());
  let nameTouched = $state(false);
  let saving = $state(false);
  /** Neu gezeichnet je Öffnen - die Gruppenwahl übernimmt ihren Anfang nur einmal. */
  let generation = $state(0);

  $effect(() => {
    if (!open) return;
    const source = table;
    draft = source
      ? {
          name: source.name, label_de: source.label_de, label_en: source.label_en, plural_de: source.plural_de,
          plural_en: source.plural_en, icon: source.icon, prefix: source.prefix, title_field: source.title_field,
          read_groups: [...(source.read_groups ?? ['*'])], write_groups: [...(source.write_groups ?? ['*'])], in_menu: source.in_menu,
          per_company: source.per_company ?? false
        }
      : empty();
    nameTouched = Boolean(source);
    untrack(() => generation++);
  });

  // Der Name folgt der Mehrzahl, bis man ihn selbst ändert.
  $effect(() => {
    if (!table && !nameTouched) draft.name = tableName(draft.plural_de);
  });

  let nameValid = $derived(TABLE_NAME_PATTERN.test(draft.name) && draft.name.length <= TABLE_NAME_MAX);
  let prefixValid = $derived(!draft.prefix || PREFIX_PATTERN.test(draft.prefix));
  let titleOptions = $derived(fields.filter((f) => ['text', 'number', 'date', 'choice'].includes(f.kind)));
  let ready = $derived(Boolean(draft.label_de.trim() && draft.plural_de.trim()) && nameValid && prefixValid);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!ready) return;
    saving = true;
    const body: CustomTableDraft = {
      ...draft,
      label_de: draft.label_de.trim(),
      label_en: draft.label_en.trim(),
      plural_de: draft.plural_de.trim(),
      plural_en: draft.plural_en.trim()
    };
    try {
      const saved = table ? await updateCustomTable(table.id, body) : await createCustomTable(body);
      toast.success(t(table ? 'customTables.saved' : 'customTables.created', { name: saved.plural }));
      open = false;
      onsaved(saved);
    } catch (e) {
      toast.error(t('customTables.notSaved'), { description: (e as Error).message });
    } finally {
      saving = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{table ? t('customTables.edit.title') : t('customTables.create.title')}</Sheet.Title>
      {#if table}<Sheet.Description class="font-mono">{table.name}</Sheet.Description>{/if}
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="ct-label-de">{t('customTables.label.de')}</Label>
          <Input id="ct-label-de" bind:value={draft.label_de} maxlength={80} required />
        </div>
        <div class="space-y-1.5">
          <Label for="ct-plural-de">{t('customTables.plural.de')}</Label>
          <Input id="ct-plural-de" bind:value={draft.plural_de} maxlength={80} required />
        </div>
        <div class="space-y-1.5">
          <Label for="ct-label-en">{t('customTables.label.en')}</Label>
          <Input id="ct-label-en" bind:value={draft.label_en} maxlength={80} />
        </div>
        <div class="space-y-1.5">
          <Label for="ct-plural-en">{t('customTables.plural.en')}</Label>
          <Input id="ct-plural-en" bind:value={draft.plural_en} maxlength={80} />
        </div>
      </div>
      <div class="space-y-1.5">
        <Label for="ct-name" class="inline-flex items-center gap-1.5">{t('customTables.name')}<InfoHint text={t('customTables.name.hint')} /></Label>
        <Input
          id="ct-name"
          class="font-mono"
          bind:value={draft.name}
          disabled={Boolean(table)}
          maxlength={TABLE_NAME_MAX}
          aria-invalid={draft.name !== '' && !nameValid}
          oninput={() => (nameTouched = true)}
        />
        {#if draft.name !== '' && !nameValid}<p class="text-xs text-destructive">{t('customTables.name.invalid')}</p>{/if}
      </div>
      <div class="space-y-1.5">
        <Label id="ct-icon-label">{t('customTables.icon')}</Label>
        <div class="grid grid-cols-8 gap-1 rounded-md border bg-muted/40 p-1.5" role="radiogroup" aria-labelledby="ct-icon-label">
          {#each ICON_NAMES as name (name)}
            {@const Icon = icon(name)}
            <button
              type="button"
              role="radio"
              aria-checked={draft.icon === name}
              aria-label={name}
              title={name}
              onclick={() => (draft.icon = name)}
              class="flex aspect-square items-center justify-center rounded-md transition-colors {draft.icon === name
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:bg-accent hover:text-foreground'}"
            >
              <Icon size={16} />
            </button>
          {/each}
        </div>
      </div>
      <div class="grid gap-4 sm:grid-cols-2">
        <div class="space-y-1.5">
          <Label for="ct-prefix" class="inline-flex items-center gap-1.5">{t('customTables.prefix')}<InfoHint text={t('customTables.prefix.hint')} /></Label>
          <Input
            id="ct-prefix"
            class="font-mono uppercase"
            value={draft.prefix}
            maxlength={8}
            placeholder="FZ"
            aria-invalid={!prefixValid}
            oninput={(e: Event) => (draft.prefix = (e.currentTarget as HTMLInputElement).value.toUpperCase().replace(/[^A-Z0-9]/g, ''))}
          />
          {#if !prefixValid}<p class="text-xs text-destructive">{t('customTables.prefix.invalid')}</p>{/if}
        </div>
        <div class="space-y-1.5">
          <Label for="ct-title" class="inline-flex items-center gap-1.5">{t('customTables.titleField')}<InfoHint text={t('customTables.titleField.hint')} /></Label>
          <select id="ct-title" class={selectClass} bind:value={draft.title_field} disabled={!titleOptions.length}>
            <option value="">{t('customTables.titleField.none')}</option>
            {#each titleOptions as field (field.id)}<option value={field.name}>{fieldLabel(field, language.locale)}</option>{/each}
          </select>
        </div>
      </div>
      {#key generation}
        <div class="space-y-1.5">
          <Label for="ct-read" class="inline-flex items-center gap-1.5">{t('customTables.read')}<InfoHint text={t('customTables.access.hint')} /></Label>
          <GroupAccess id="ct-read" bind:groups={draft.read_groups} known={groups} />
        </div>
        <div class="space-y-1.5">
          <Label for="ct-write">{t('customTables.write')}</Label>
          <GroupAccess id="ct-write" bind:groups={draft.write_groups} known={groups} />
        </div>
      {/key}
      <div class="flex items-center justify-between gap-2">
        <Label for="ct-menu" class="inline-flex items-center gap-1.5">{t('customTables.inMenu')}<InfoHint text={t('customTables.inMenu.hint')} /></Label>
        <Switch id="ct-menu" checked={draft.in_menu} onCheckedChange={(v: boolean) => (draft.in_menu = v)} />
      </div>
      {#if companies.several || draft.per_company}
        <!-- Mehrere Unternehmen (Core 1.3.5): je Unternehmen getrennt oder für alle gemeinsam. -->
        <div class="flex items-center justify-between gap-2">
          <Label for="ct-company" class="inline-flex items-center gap-1.5">{t('customTables.perCompany')}<InfoHint text={t('customTables.perCompany.hint')} /></Label>
          <Switch id="ct-company" checked={draft.per_company ?? false} onCheckedChange={(v: boolean) => (draft.per_company = v)} />
        </div>
      {/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !ready}>{saving ? t('customTables.saving') : t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
