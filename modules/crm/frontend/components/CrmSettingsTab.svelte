<script lang="ts">
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import type { ModuleSettingsTabProps } from '#core/platform/moduleSettings.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { CrmSettings } from '../lib/settings';

  /**
   * Was jedes Konto im CRM für sich einstellt: wie ein Lead aussieht. Welches eigene Telefonskript
   * zu welcher Anrufart gehört, stellt die Erweiterung „Anrufe“ ein (Platz `crm.settings.account`).
   */
  let { values, set, isDirty, discard }: ModuleSettingsTabProps = $props();

  let settings = $derived(values as unknown as CrmSettings);
</script>

<div class="space-y-8">
  <SettingsSection title={t('crm.settings.display')} dirty={isDirty('display')} ondiscard={() => discard('display')}>
    <label class="flex items-center gap-2 text-sm">
      <Switch checked={settings.show_website} onCheckedChange={(v) => set('show_website', v)} />
      {t('crm.settings.showWebsite')}
    </label>
  </SettingsSection>

</div>
