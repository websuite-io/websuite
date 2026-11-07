<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ArrowDown, ArrowUp, GripVertical, List, Pencil, Plus, ShieldCheck, Trash2 } from '@lucide/svelte';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import {
    deleteCustomField,
    fieldLabel,
    loadCustomFieldTables,
    reorderCustomFields,
    saveCustomChecks,
    type CustomField,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import SettingsSection from '../SettingsSection.svelte';
  import CustomFieldSheet from './CustomFieldSheet.svelte';
  import CheckSheet from './CheckSheet.svelte';
  import { describeCondition, ruleFieldOptions } from './ruleOptions';

  /**
   * Die Felder einer Tabelle (Core 1.3.4, nur Administratoren) - Einstellungen → Anpassen → Felder
   * und Tabellen, Klick auf eine Tabelle: ihre eigenen Felder anlegen, bearbeiten, ordnen (ziehen
   * oder Pfeile), löschen; darunter die Prüfungen beim Speichern (Regeln ohne Code, Stufe 3).
   * Für die Tabellen der Module wie für eigene Tabellen (Stufe 4) - deren Felder sind Zusatzfelder.
   *
   * Die Liste der Tabellen, ruhende Felder und das Anpassungspaket stehen in
   * `custom-tables/FieldsAndTablesSettings.svelte`.
   */
  interface Props {
    /** Die Tabelle (`crm_organisation`, `t_fahrzeuge`). */
    only: string;
    /** Nach jeder Änderung - etwa um die Zahl der Felder neu zu zeigen. */
    onchange?: () => void;
  }

  let { only, onchange }: Props = $props();

  let tables = $state<CustomFieldTable[] | null>(null);
  let error = $state('');
  let sheetOpen = $state(false);
  let sheetTable = $state<CustomFieldTable | null>(null);
  let sheetField = $state<CustomField | null>(null);
  let dragging = $state<{ table: string; id: string } | null>(null);
  let checkOpen = $state(false);
  let checkTable = $state<CustomFieldTable | null>(null);
  let checkIndex = $state<number | null>(null);

  function openCheck(table: CustomFieldTable, index: number | null) {
    checkTable = table;
    checkIndex = index;
    checkOpen = true;
  }

  async function removeCheck(table: CustomFieldTable, index: number) {
    const ok = await confirmAction({
      title: t('customFields.checks.delete.title'),
      description: table.checks?.[index]?.message_de ?? '',
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await saveCustomChecks(table.name, (table.checks ?? []).filter((_, i) => i !== index));
      toast.success(t('customFields.checks.deleted'));
      await reload();
    } catch (e) {
      toast.error(t('customFields.notDeleted'), { description: (e as Error).message });
    }
  }

  /** Was neben der Art steht: berechnet, sichtbar wenn, Pflicht wenn. */
  function ruleNote(field: CustomField): string {
    const notes: string[] = [];
    if (field.rules?.formula) notes.push(t('customFields.rules.note.formula'));
    if (field.rules?.visible_if) notes.push(t('customFields.rules.note.visible'));
    if (field.rules?.required_if) notes.push(t('customFields.rules.note.required'));
    return notes.length ? ` · ${notes.join(' · ')}` : '';
  }

  const checkMessage = (check: { message_de: string; message_en: string }) =>
    language.locale.startsWith('en') && check.message_en ? check.message_en : check.message_de;

  onMount(() => void reload());

  async function reload() {
    try {
      tables = await loadCustomFieldTables(true);
      error = '';
      onchange?.();
    } catch (e) {
      error = (e as Error).message;
    }
  }

  /** Was hier steht: die eine Tabelle. Ziele für Verweise bleiben alle (`tables`). */
  let shown = $derived((tables ?? []).filter((table) => table.name === only));

  function openSheet(table: CustomFieldTable, field: CustomField | null) {
    sheetTable = table;
    sheetField = field;
    sheetOpen = true;
  }

  async function move(table: CustomFieldTable, from: number, to: number) {
    if (to < 0 || to >= table.fields.length || from === to) return;
    const fields = [...table.fields];
    const [field] = fields.splice(from, 1);
    fields.splice(to, 0, field);
    table.fields = fields;
    try {
      await reorderCustomFields(table.name, fields.map((f) => f.id));
    } catch (e) {
      toast.error(t('customFields.notSaved'), { description: (e as Error).message });
      await reload();
    }
  }

  function drop(table: CustomFieldTable, target: string) {
    if (!dragging || dragging.table !== table.name) return;
    const from = table.fields.findIndex((f) => f.id === dragging!.id);
    const to = table.fields.findIndex((f) => f.id === target);
    dragging = null;
    void move(table, from, to);
  }

  async function remove(field: CustomField) {
    const ok = await confirmAction({
      title: t('customFields.delete.title', { name: fieldLabel(field, language.locale) }),
      description: t('customFields.delete.text'),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      const { values } = await deleteCustomField(field.id);
      toast.success(t('customFields.deleted', { name: fieldLabel(field, language.locale), count: values }));
      await reload();
    } catch (e) {
      toast.error(t('customFields.notDeleted'), { description: (e as Error).message });
    }
  }

  const kindLabel = (field: CustomField) => t(`customFields.kind.${field.kind}`);
</script>

{#if error}
  <Alert variant="destructive"><AlertDescription>{t('customFields.loadFailed', { error })}</AlertDescription></Alert>
{:else if !tables}
  <div class="space-y-3"><Skeleton class="h-24 w-full" /><Skeleton class="h-40 w-full" /></div>
{:else}
  <div class="space-y-8">
    {#if shown.length === 0}
      <p class="text-sm text-muted-foreground">{t('data.notFound')}</p>
    {/if}
    {#each shown as table (table.name)}
      <SettingsSection title={t('customTables.fields')} description={t('customFields.table.description')}>
        {#if table.fields.length === 0}
          <p class="text-sm text-muted-foreground">{t('customFields.empty')}</p>
        {:else}
          <ul class="divide-y rounded-md border bg-muted/40">
            {#each table.fields as field, index (field.id)}
              <li
                class="flex items-center gap-2 px-2 py-2 {dragging?.id === field.id ? 'opacity-50' : ''}"
                draggable="true"
                ondragstart={() => (dragging = { table: table.name, id: field.id })}
                ondragend={() => (dragging = null)}
                ondragover={(e) => dragging?.table === table.name && e.preventDefault()}
                ondrop={(e) => {
                  e.preventDefault();
                  drop(table, field.id);
                }}
              >
                <GripVertical size={16} class="shrink-0 cursor-grab text-muted-foreground max-sm:hidden" aria-hidden="true" />
                <!-- Die Zeile selbst öffnet das Bearbeiten - am Handy bleibt so Platz für den Namen. -->
                <button type="button" class="min-w-0 flex-1 text-left" onclick={() => openSheet(table, field)}>
                  <span class="flex items-center gap-2 text-sm font-medium">
                    <span class="truncate">{fieldLabel(field, language.locale)}</span>
                    {#if field.required}<Badge variant="secondary">{t('customFields.required')}</Badge>{/if}
                  </span>
                  <span class="block truncate text-xs text-muted-foreground"><span class="font-mono">{field.name}</span> · {kindLabel(field)}{ruleNote(field)}</span>
                </button>
                {#if field.in_list}
                  <span class="max-sm:hidden"><Hint text={t('customFields.inList')}><List size={16} class="shrink-0 text-muted-foreground" aria-label={t('customFields.inList')} /></Hint></span>
                {/if}
                <Hint text={t('customFields.up')}>
                  <Button size="icon-sm" variant="ghost" disabled={index === 0} onclick={() => move(table, index, index - 1)} aria-label={t('customFields.up')}><ArrowUp /></Button>
                </Hint>
                <Hint text={t('customFields.down')}>
                  <Button size="icon-sm" variant="ghost" disabled={index === table.fields.length - 1} onclick={() => move(table, index, index + 1)} aria-label={t('customFields.down')}><ArrowDown /></Button>
                </Hint>
                <span class="max-sm:hidden">
                  <Hint text={t('customFields.edit')}>
                    <Button size="icon-sm" variant="ghost" onclick={() => openSheet(table, field)} aria-label={t('customFields.edit')}><Pencil /></Button>
                  </Hint>
                </span>
                <Hint text={t('common.delete')}>
                  <Button size="icon-sm" variant="ghost" class="text-destructive" onclick={() => remove(field)} aria-label={t('common.delete')}><Trash2 /></Button>
                </Hint>
              </li>
            {/each}
          </ul>
        {/if}
        {#if table.checks?.length}
          <div class="space-y-1.5">
            <p class="inline-flex items-center gap-1.5 text-sm font-medium">{t('customFields.checks.title')}<InfoHint text={t('customFields.checks.hint')} /></p>
            <ul class="divide-y rounded-md border bg-muted/40">
              {#each table.checks as check, index (check.id ?? index)}
                <li class="flex items-center gap-2 px-2 py-2">
                  <ShieldCheck size={16} class="shrink-0 text-muted-foreground max-sm:hidden" aria-hidden="true" />
                  <button type="button" class="min-w-0 flex-1 text-left" onclick={() => openCheck(table, index)}>
                    <span class="block truncate text-sm font-medium">{checkMessage(check)}</span>
                    <span class="block truncate text-xs text-muted-foreground">
                      {t('customFields.checks.whenShort')} {describeCondition(check.condition, ruleFieldOptions(table, t, language.locale), t)}
                    </span>
                  </button>
                  <span class="max-sm:hidden">
                    <Hint text={t('customFields.edit')}>
                      <Button size="icon-sm" variant="ghost" onclick={() => openCheck(table, index)} aria-label={t('customFields.edit')}><Pencil /></Button>
                    </Hint>
                  </span>
                  <Hint text={t('common.delete')}>
                    <Button size="icon-sm" variant="ghost" class="text-destructive" onclick={() => removeCheck(table, index)} aria-label={t('common.delete')}><Trash2 /></Button>
                  </Hint>
                </li>
              {/each}
            </ul>
          </div>
        {/if}
        <div class="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onclick={() => openSheet(table, null)}><Plus />{t('customFields.create')}</Button>
          <Button size="sm" variant="outline" onclick={() => openCheck(table, null)}><ShieldCheck />{t('customFields.checks.create')}</Button>
        </div>
      </SettingsSection>
    {/each}

  </div>

  {#if sheetTable}
    <CustomFieldSheet bind:open={sheetOpen} table={sheetTable} {tables} field={sheetField} onsaved={reload} />
  {/if}
  {#if checkTable}
    <CheckSheet bind:open={checkOpen} table={checkTable} index={checkIndex} onsaved={reload} />
  {/if}
{/if}
