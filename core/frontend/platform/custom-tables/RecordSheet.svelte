<script lang="ts">
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import { customPayload, customValues } from '#core/api/customFields.ts';
  import type { CustomTableInfo } from '#core/api/customTables.ts';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { createRecord, updateRecord, type CustomRecordRow } from './records';

  /**
   * Einen Datensatz einer eigenen Tabelle anlegen oder bearbeiten. Die Felder sind Zusatzfelder -
   * `<CustomFields editable>` zeichnet sie samt Regeln (sichtbar wenn, Pflicht wenn, berechnet);
   * geprüft wird am Server wie überall.
   */
  interface Props {
    open: boolean;
    table: CustomTableInfo;
    record?: CustomRecordRow | null;
    /** Gibt es Felder? Ohne Felder gibt es nichts einzutragen. */
    hasFields: boolean;
    onsaved?: (record: CustomRecordRow) => void;
  }

  let { open = $bindable(), table, record = null, hasFields, onsaved }: Props = $props();

  let custom = $state<Record<string, unknown>>({});
  let saving = $state(false);
  /** Unter „Alle“ bei einer Tabelle je Unternehmen: wem der neue Datensatz gehört (Core 1.3.5). */
  let company = $state('');

  $effect(() => {
    if (!open) return;
    custom = customValues(record);
    company = '';
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    try {
      const payload: Record<string, unknown> = customPayload(custom, (record ?? {}) as Record<string, unknown>);
      if (!record && table.per_company && company) payload.company_id = company;
      const saved = record ? await updateRecord(table.name, record.id, payload) : await createRecord(table.name, payload);
      toast.success(t(record ? 'data.saved' : 'data.created', { id: saved.display_id }));
      open = false;
      onsaved?.(saved);
    } catch (e) {
      toast.error(t('data.notSaved'), { description: (e as Error).message });
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>
        {record ? t('data.edit.title', { label: table.label }) : t('data.create.title', { label: table.label })}
        {#if record}<span class="text-sm font-normal text-muted-foreground">{record.display_id}</span>{/if}
      </Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if hasFields}
        <CustomFields table={table.name} row={record ?? {}} editable bind:values={custom} idPrefix="rec" />
      {:else}
        <p class="text-sm text-muted-foreground">{t('data.noFields')}</p>
        {#if $currentUser?.is_staff}
          <Button size="sm" variant="outline" href="/settings?tab=anpassen&bereich=tabellen&tabelle={table.name}">{t('data.addFields')}</Button>
        {/if}
      {/if}
      <!-- Unter „Alle“: wem der neue Datensatz gehört - nach den Feldern, die Vorgabe passt meist. -->
      {#if !record && table.per_company}<CompanyField bind:value={company} id="rec-company" />{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving}>{t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
