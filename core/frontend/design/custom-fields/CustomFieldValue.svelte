<script lang="ts">
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { choiceLabel, isEmpty, rowHref, type CustomField } from '#core/api/customFields.ts';
  import { knownLabel, resolveLabels } from './references';

  /**
   * Ein Wert eines Zusatzfelds zum Lesen - in einer Zelle der Liste oder auf der Detailseite.
   * Ein Verweis wird zum Link, wenn das Modul der Zieltabelle die Seite einer Zeile meldet
   * (`Table.row_href` → `targetHref`); nur Pfade dieser App (`rowHref` prüft mit `appPath`).
   */
  interface Props {
    field: CustomField;
    value: unknown;
    targetColumns?: string[];
    /** Vorlage der Adresse einer Zeile der Zieltabelle, etwa `/crm/organisation/{id}`. */
    targetHref?: string;
  }

  let { field, value, targetColumns = [], targetHref = '' }: Props = $props();

  let reference = $state('');
  $effect(() => {
    if (field.kind !== 'reference' || isEmpty(value)) return;
    const target = field.options.target ?? '';
    const id = String(value);
    reference = knownLabel(target, id) ?? '';
    if (!reference) void resolveLabels(target, targetColumns, [id]).then(() => (reference = knownLabel(target, id) || '–'));
  });

  let shown = $derived.by(() => {
    if (field.kind === 'boolean') return value === true ? t('customFields.yes') : value === false ? t('customFields.no') : '–';
    if (isEmpty(value)) return '–';
    switch (field.kind) {
      case 'number':
        return Number(value).toLocaleString(language.locale);
      case 'date':
        return new Date(`${String(value)}T00:00:00`).toLocaleDateString(language.locale);
      case 'choice':
        return choiceLabel(field, value, language.locale);
      case 'reference':
        return reference || '…';
      default:
        return String(value);
    }
  });

  // Nur, wenn es den Datensatz für dieses Konto gibt - ein Link ins Leere hilft keinem.
  let href = $derived(field.kind === 'reference' && reference && reference !== '–' ? rowHref(targetHref, value) : undefined);
</script>

{#if href}
  <!-- In einer Zeile der Liste öffnet der Klick den Verweis, nicht die Zeile. -->
  <a {href} class="underline-offset-4 hover:underline" onclick={(e) => e.stopPropagation()}>{shown}</a>
{:else}
  <span class={field.kind === 'longtext' ? 'whitespace-pre-line' : ''}>{shown}</span>
{/if}
