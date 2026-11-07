<script lang="ts" module>
  /** `label` ist ein Schlüssel für `t()`; die Texte der Auswahl (`options`) sind fertig. */
  export type Field =
    | { key: string; label: string; type: 'text' | 'email' | 'url' | 'textarea'; required?: boolean }
    | { key: string; label: string; type: 'select'; options: { value: string; label: string }[] }
    | { key: 'phone'; label: string; type: 'phone' };
</script>

<script lang="ts">
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { checkPhone } from '../lib/phone';

  /**
   * Anlegen und Bearbeiten in einem Sheet - für Organisation, Kontakt und Lead.
   *
   * Die Felder beschreibt die Aufrufstelle; hier wird nur gezeichnet und
   * eingesammelt. Ein Sheet statt eines Dialogs, weil es auf dem Handy von
   * unten kommt und am Desktop die Liste daneben stehen lässt.
   */
  interface Props {
    open: boolean;
    title: string;
    fields: Field[];
    values: Record<string, unknown>;
    onsave: (values: Record<string, unknown>) => Promise<void>;
    /** Die Tabelle, deren Zusatzfelder (Core 1.3.4) unter den Feldern stehen - `crm_organizations`. */
    custom?: string;
    /**
     * Beim Anlegen „Unternehmen“ wählen (CRM 0.8, getrennte Kundenkartei) - das Feld erscheint nur
     * unter „Alle“; der Wert kommt als `company_id` mit.
     */
    company?: boolean;
  }

  let { open = $bindable(), title, fields, values, onsave, custom, company = false }: Props = $props();

  let draft = $state<Record<string, unknown>>({});
  let saving = $state(false);
  let error = $state('');

  $effect(() => {
    if (open) {
      draft = { phone_country: '+49', ...values };
      error = '';
    }
  });

  let phoneProblems = $derived(
    fields.some((f) => f.type === 'phone')
      ? checkPhone({
          phone_country: String(draft.phone_country ?? ''),
          phone_area: String(draft.phone_area ?? ''),
          phone_number: String(draft.phone_number ?? ''),
          phone_extension: String(draft.phone_extension ?? '')
        })
      : []
  );

  let missing = $derived(
    fields.filter((f) => 'required' in f && f.required && !String(draft[f.key] ?? '').trim())
  );

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (missing.length || phoneProblems.length) return;
    saving = true;
    error = '';
    try {
      // Zusatzfelder nur, wenn sie sich geändert haben - ein Wert, den es so nicht mehr gibt
      // (eine entfernte Auswahl), soll das Speichern der anderen Felder nicht aufhalten.
      const changed = Object.fromEntries(
        Object.entries(draft).filter(([key, value]) => !key.startsWith('x_') || value !== values[key])
      );
      await onsave(changed);
      open = false;
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{title}</Sheet.Title>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      {#if company}<CompanyField id="f-company" bind:value={draft.company_id as string} />{/if}
      {#each fields as field (field.key)}
        <div class="space-y-1.5">
          <Label for="f-{field.key}">{t(field.label)}</Label>
          {#if field.type === 'textarea'}
            <Textarea id="f-{field.key}" rows={4} bind:value={draft[field.key] as string} />
          {:else if field.type === 'select'}
            <select
              id="f-{field.key}"
              class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              bind:value={draft[field.key]}
            >
              {#each field.options as option (option.value)}
                <option value={option.value}>{option.label}</option>
              {/each}
            </select>
          {:else if field.type === 'phone'}
            <div class="grid grid-cols-[4.5rem_4.5rem_1fr_4rem] gap-2">
              <Input id="f-phone" aria-label={t('crm.field.phoneCountry')} placeholder="+49" bind:value={draft.phone_country as string} />
              <Input aria-label={t('crm.phone.areaWithoutZero')} placeholder="30" inputmode="numeric" bind:value={draft.phone_area as string} />
              <Input aria-label={t('crm.field.phoneNumber')} placeholder="1234567" inputmode="numeric" bind:value={draft.phone_number as string} />
              <Input aria-label={t('crm.field.phoneExtension')} placeholder={t('crm.phone.extensionShort')} inputmode="numeric" bind:value={draft.phone_extension as string} />
            </div>
            <p class="text-xs text-muted-foreground">{t('crm.phone.help')}</p>
            {#each phoneProblems as problem (problem)}
              <p class="text-xs text-destructive">{t(problem)}</p>
            {/each}
          {:else}
            <Input id="f-{field.key}" type={field.type} bind:value={draft[field.key] as string} />
          {/if}
        </div>
      {/each}
      {#if custom}<CustomFields table={custom} editable bind:values={draft} />{/if}
      {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || missing.length > 0 || phoneProblems.length > 0}>
          {saving ? t('crm.common.saving') : t('common.save')}
        </Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
