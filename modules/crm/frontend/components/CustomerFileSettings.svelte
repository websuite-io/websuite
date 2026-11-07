<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadCustomerFile, saveCustomerFile, type CustomerFile } from '../lib/companyStates';

  /**
   * Die Kundenkartei gemeinsam oder je Unternehmen getrennt (CRM 0.8) - gilt fürs Team, nur Admins,
   * erst ab zwei Unternehmen gezeigt (`SettingsPage`). Wirkt sofort und ändert keine Daten: der
   * Server führt beide Formen immer (`modules/crm/backend/states.py`).
   */
  let value = $state<CustomerFile | ''>('');
  let saving = $state(false);

  onMount(async () => {
    value = await loadCustomerFile();
  });

  async function choose(next: CustomerFile) {
    const before = value;
    value = next;
    saving = true;
    try {
      value = await saveCustomerFile(next);
      toast.success(t('crm.customerFile.saved', { mode: t(`crm.customerFile.${value}`) }));
    } catch (e) {
      value = before;
      toast.error(t('crm.customerFile.notSaved', { error: (e as Error).message }));
    } finally {
      saving = false;
    }
  }
</script>

<SettingsSection title={t('crm.customerFile.title')} description={t('crm.customerFile.hint')}>
  <select
    aria-label={t('crm.customerFile.title')}
    class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm sm:max-w-sm"
    {value}
    disabled={!value || saving}
    onchange={(e) => void choose(e.currentTarget.value as CustomerFile)}
  >
    <option value="shared">{t('crm.customerFile.shared')}</option>
    <option value="separate">{t('crm.customerFile.separate')}</option>
  </select>
</SettingsSection>
