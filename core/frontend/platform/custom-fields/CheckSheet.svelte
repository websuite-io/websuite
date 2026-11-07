<script lang="ts">
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { saveCustomChecks, type CustomCheck, type CustomFieldTable } from '#core/api/customFields.ts';
  import type { Condition } from '#core/api/customRules.ts';
  import ConditionEditor from './ConditionEditor.svelte';
  import { conditionReady, newItem, packCondition, ruleFieldOptions } from './ruleOptions';

  /**
   * Eine Prüfung beim Speichern anlegen oder bearbeiten: trifft die Bedingung zu, scheitert das
   * Speichern mit der Meldung. Gespeichert wird die ganze Liste der Tabelle (`PUT /checks/{table}`).
   */
  interface Props {
    open: boolean;
    table: CustomFieldTable;
    /** Die Stelle in `table.checks` - `null` legt eine neue an. */
    index: number | null;
    onsaved: () => void;
  }

  let { open = $bindable(), table, index, onsaved }: Props = $props();

  let condition = $state<Condition | undefined>(undefined);
  let messageDe = $state('');
  let messageEn = $state('');
  let saving = $state(false);

  let options = $derived(ruleFieldOptions(table, t, language.locale));

  $effect(() => {
    if (!open) return;
    const check = index === null ? null : (table.checks ?? [])[index];
    condition = check ? JSON.parse(JSON.stringify(check.condition)) : { match: 'all', items: [newItem(options)] };
    messageDe = check?.message_de ?? '';
    messageEn = check?.message_en ?? '';
  });

  let ready = $derived(Boolean(messageDe.trim()) && Boolean(condition?.items.length) && conditionReady(condition));

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!ready) return;
    saving = true;
    const check: CustomCheck = { condition: packCondition(condition)!, message_de: messageDe.trim(), message_en: messageEn.trim() };
    const checks = [...(table.checks ?? [])];
    if (index === null) checks.push(check);
    else checks[index] = check;
    try {
      await saveCustomChecks(table.name, checks);
      toast.success(t('customFields.checks.saved'));
      open = false;
      onsaved();
    } catch (e) {
      toast.error(t('customFields.notSaved'), { description: (e as Error).message });
    } finally {
      saving = false;
    }
  }
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <Sheet.Title>{index === null ? t('customFields.checks.create.title') : t('customFields.checks.edit.title')}</Sheet.Title>
      <Sheet.Description>{t(table.label)}</Sheet.Description>
    </Sheet.Header>
    <form class="space-y-4 px-4 pb-6" onsubmit={submit}>
      <div class="space-y-1.5">
        <p class="flex items-center gap-1.5 text-sm font-medium">{t('customFields.checks.when')}<InfoHint text={t('customFields.checks.when.hint')} /></p>
        <ConditionEditor id="check" bind:condition {options} />
      </div>
      <div class="space-y-1.5">
        <Label for="check-message-de">{t('customFields.checks.message.de')}</Label>
        <Input id="check-message-de" bind:value={messageDe} maxlength={200} required />
      </div>
      <div class="space-y-1.5">
        <Label for="check-message-en">{t('customFields.checks.message.en')}</Label>
        <Input id="check-message-en" bind:value={messageEn} maxlength={200} />
      </div>
      <div class="flex gap-2">
        <Button type="submit" disabled={saving || !ready}>{saving ? t('customFields.saving') : t('common.save')}</Button>
        <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      </div>
    </form>
  </Sheet.Content>
</Sheet.Root>
