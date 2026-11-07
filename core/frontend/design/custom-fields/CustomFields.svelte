<script lang="ts">
  import { Pencil } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import {
    fieldLabel,
    fieldStates,
    loadCustomFieldTables,
    type CustomField,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import CustomFieldInput from './CustomFieldInput.svelte';
  import CustomFieldValue from './CustomFieldValue.svelte';

  /**
   * Die Zusatzfelder einer Zeile (Core 1.3.4) - ohne dass das Modul sie kennt.
   *
   * - `<CustomFields table="crm_organizations" row={org} onedit={…} />`: die Karte „Weitere
   *   Angaben“ auf der Detailseite. Ohne Felder erscheint nichts.
   * - `<CustomFields table="…" editable bind:values={draft} />`: die Eingaben im Formular - sie
   *   schreiben `x_…` in den Entwurf; das Modul schickt sie mit (`toPayload`).
   *
   * Regeln ohne Code (Stufe 3): ein Feld mit „sichtbar wenn“ erscheint nur, wenn die Bedingung
   * zutrifft; „Pflicht wenn“ setzt den Stern; ein berechnetes Feld zeigt, was der Server
   * speichern wird, und lässt sich nicht bearbeiten. Bedingungen über eingebaute Spalten (Status …)
   * lesen `context` - im Formular die Zeile mit dem Entwurf des Moduls darüber.
   */
  interface Props {
    table: string;
    /** Die Zeile aus `/api/db` - ihre Spalten `x_…` sind die Werte. */
    row?: object;
    editable?: boolean;
    values?: Record<string, unknown>;
    /** Bleistift an der Karte - öffnet das Formular des Moduls. */
    onedit?: () => void;
    /** Vorsilbe der Kennungen der Eingaben - wenn ein Formular die Felder zweier Tabellen zeigt. */
    idPrefix?: string;
    /** Die eingebauten Spalten der Zeile für Regeln („sichtbar wenn Status = …“) - im Formular mit dem Entwurf. */
    context?: object;
    /** Überschrift der Karte - Vorgabe „Weitere Angaben“; eine eigene Tabelle hat nur diese Angaben. */
    title?: string;
  }

  let { table, row = {}, editable = false, values = $bindable({}), onedit, idPrefix = 'cf', context = {}, title }: Props = $props();

  let tables = $state<CustomFieldTable[]>([]);
  $effect(() => {
    void loadCustomFieldTables()
      .then((all) => (tables = all))
      .catch(() => (tables = []));
  });

  let entry = $derived(tables.find((item) => item.name === table));
  let fields = $derived<CustomField[]>(entry?.fields ?? []);
  /** Die Zeile, wie Regeln sie sehen: Spalten, Werte der Zeile, im Formular der Entwurf darüber. */
  let record = $derived<Record<string, unknown>>(
    editable ? { ...(row as object), ...(context as object), ...values } : { ...(row as object), ...(context as object) }
  );
  let states = $derived(entry ? fieldStates(entry, record) : {});
  let shown = $derived(fields.filter((field) => states[field.name]?.visible !== false));
  const targetOf = (field: CustomField) => tables.find((entry) => entry.name === field.options.target);
  const columnsOf = (field: CustomField) => targetOf(field)?.label_columns ?? [];
</script>

{#if shown.length}
  {#if editable}
    {#each shown as field (field.id)}
      {@const state = states[field.name]}
      <div class="space-y-1.5">
        {#if state?.computed}
          <Label class="inline-flex items-center gap-1.5">{fieldLabel(field, language.locale)}<InfoHint text={t('customFields.computed.hint')} /></Label>
          <div class="flex min-h-9 items-center rounded-md border bg-muted/40 px-3 text-sm" data-computed={field.name}>
            <CustomFieldValue {field} value={state.value} targetColumns={columnsOf(field)} />
          </div>
        {:else}
          <Label for="{idPrefix}-{field.name}">{fieldLabel(field, language.locale)}{state?.required ? ' *' : ''}</Label>
          <CustomFieldInput id="{idPrefix}-{field.name}" {field} bind:value={values[field.name]} targetColumns={columnsOf(field)} />
        {/if}
      </div>
    {/each}
  {:else}
    <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <div class="flex items-center justify-between gap-2">
        <h3 class="text-sm font-medium">{title ?? t('customFields.card.title')}</h3>
        {#if onedit}
          <Hint text={t('customFields.card.edit')}>
            <Button size="icon" variant="ghost" onclick={onedit} aria-label={t('customFields.card.edit')}><Pencil size={16} /></Button>
          </Hint>
        {/if}
      </div>
      <dl class="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-4 gap-y-2 text-sm">
        {#each shown as field (field.id)}
          <dt class="truncate text-muted-foreground">{fieldLabel(field, language.locale)}</dt>
          <dd class="min-w-0 break-words"><CustomFieldValue {field} value={(row as Record<string, unknown>)[field.name]} targetColumns={columnsOf(field)} targetHref={targetOf(field)?.row_href} /></dd>
        {/each}
      </dl>
    </div>
  {/if}
{/if}
