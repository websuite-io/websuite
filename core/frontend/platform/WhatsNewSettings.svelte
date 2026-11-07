<script lang="ts">
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import SettingsSection from './SettingsSection.svelte';
  import { setWhatsNewEnabled, whatsNewEnabled } from './whatsNewState.svelte';

  /** Mein Konto → Darstellung: kommt „Neu in …“ nach einem Update von selbst? Gilt je Konto. */
  let enabled = $state(true);
  let ready = $state(false);

  onMount(async () => {
    try {
      enabled = await whatsNewEnabled();
    } finally {
      ready = true;
    }
  });

  async function change(value: boolean) {
    const before = enabled;
    enabled = value;
    try {
      await setWhatsNewEnabled(value);
      toast.success(t('settings.save.saved'));
    } catch {
      enabled = before;
      toast.error(t('whatsnew.off.failed'));
    }
  }
</script>

<SettingsSection title={t('whatsnew.setting.title')}>
  <label class="flex items-center gap-2 text-sm">
    <Switch checked={enabled} disabled={!ready} onCheckedChange={change} />
    {t('whatsnew.setting.label')}
    <InfoHint text={t('whatsnew.setting.hint')} />
  </label>
</SettingsSection>
