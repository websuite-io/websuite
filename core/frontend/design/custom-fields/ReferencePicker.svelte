<script lang="ts">
  import { ChevronsUpDown, X } from '@lucide/svelte';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { knownLabel, resolveLabels, searchRecords } from './references';

  /**
   * Einen Datensatz einer anderen Tabelle wählen - für Zusatzfelder der Art „Verweis“.
   * Gesucht wird am Server (`q=`), also findet es auch in großen Tabellen, und nur, was das
   * Konto sehen darf.
   */
  interface Props {
    id?: string;
    table: string;
    columns: string[];
    value: string | null;
    /** Ohne „leeren“ - bei Pflichtfeldern. */
    required?: boolean;
  }

  let { id, table, columns, value = $bindable(), required = false }: Props = $props();

  let open = $state(false);
  let text = $state('');
  let results = $state<{ id: string; label: string }[]>([]);
  let label = $state('');
  let failed = $state(false);

  $effect(() => {
    const current = value;
    if (!current) {
      label = '';
      return;
    }
    label = knownLabel(table, current) ?? '';
    if (!label) void resolveLabels(table, columns, [current]).then(() => (label = knownLabel(table, current) ?? current));
  });

  let timer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    if (!open) return;
    const needle = text;
    clearTimeout(timer);
    timer = setTimeout(async () => {
      try {
        results = await searchRecords(table, columns, needle);
        failed = false;
      } catch {
        failed = true;
      }
    }, 200);
    return () => clearTimeout(timer);
  });

  function choose(row: { id: string; label: string } | null) {
    value = row?.id ?? null;
    label = row?.label ?? '';
    open = false;
  }
</script>

<Popover.Root bind:open>
  <Popover.Trigger
    {id}
    class="flex h-9 w-full items-center justify-between gap-2 rounded-md border border-input bg-background px-3 text-left text-sm"
  >
    <span class="truncate {label ? '' : 'text-muted-foreground'}">{label || t('customFields.reference.choose')}</span>
    <ChevronsUpDown size={14} class="shrink-0 text-muted-foreground" />
  </Popover.Trigger>
  <Popover.Content align="start" class="w-(--bits-popover-anchor-width) min-w-64">
    <Input bind:value={text} placeholder={t('customFields.reference.search')} aria-label={t('customFields.reference.search')} class="h-8" />
    <ul class="max-h-60 overflow-y-auto">
      {#if !required && value}
        <li>
          <button type="button" class="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-muted-foreground hover:bg-accent" onclick={() => choose(null)}>
            <X size={14} />{t('customFields.reference.clear')}
          </button>
        </li>
      {/if}
      {#each results as row (row.id)}
        <li>
          <button
            type="button"
            class="w-full truncate rounded px-2 py-1.5 text-left hover:bg-accent {row.id === value ? 'font-medium' : ''}"
            onclick={() => choose(row)}
          >{row.label}</button>
        </li>
      {:else}
        <li class="px-2 py-1.5 text-muted-foreground">{failed ? t('customFields.reference.failed') : t('customFields.reference.none')}</li>
      {/each}
    </ul>
  </Popover.Content>
</Popover.Root>
