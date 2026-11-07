<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadWazuhSettings, saveWazuhSettings, type WazuhSettings } from './api';

  /**
   * Wazuh einrichten (Platz `libreworkspace.settings`, nur Administratoren): welche Verbindungen
   * (Wazuh-API, Indexer - beide liegen im Core, Geheimnis nie lesbar), Name des Agenten, ab welcher
   * Stufe Alarme erscheinen und ab welcher sie gemeldet werden. Speichern fragt nach frischer Anmeldung.
   */
  let settings = $state<WazuhSettings | null>(null);
  let saving = $state(false);

  onMount(async () => {
    try {
      settings = await loadWazuhSettings();
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!settings) return;
    saving = true;
    try {
      settings = await saveWazuhSettings({
        api: settings.api,
        indexer: settings.indexer,
        agent: settings.agent.trim(),
        min_level: Number(settings.min_level),
        notify_level: Number(settings.notify_level)
      });
      toast.success(t('libreworkspace.wazuh.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }
</script>

{#if !settings}
  <Skeleton class="h-48 w-full" />
{:else}
  <SettingsSection title={t('libreworkspace.wazuh.title')} description={t('libreworkspace.wazuh.hint')}>
    <form class="space-y-4" onsubmit={save}>
      <div class="grid gap-4 sm:grid-cols-2">
        <!-- min-w-0: sonst macht die längste Verbindung die Spalte breiter als die Karte. -->
        <div class="min-w-0">
          <ConnectionPicker kind="wazuh" label={t('libreworkspace.wazuh.connection.api')} bind:value={settings.api} />
        </div>
        <div class="min-w-0">
          <ConnectionPicker kind="wazuh_indexer" label={t('libreworkspace.wazuh.connection.indexer')} bind:value={settings.indexer} />
        </div>
      </div>
      <div class="grid gap-4 sm:grid-cols-3">
        <div class="space-y-1.5">
          <Label for="wazuh-agent" class="flex items-center gap-1.5">
            {t('libreworkspace.wazuh.agent')}
            <InfoHint text={t('libreworkspace.wazuh.agentHint')} />
          </Label>
          <Input id="wazuh-agent" bind:value={settings.agent} autocomplete="off" placeholder="server" />
        </div>
        <div class="space-y-1.5">
          <Label for="wazuh-min" class="flex items-center gap-1.5">
            {t('libreworkspace.wazuh.minLevel')}
            <InfoHint text={t('libreworkspace.wazuh.minLevelHint')} />
          </Label>
          <Input id="wazuh-min" type="number" min="0" max="15" step="1" bind:value={settings.min_level} />
        </div>
        <div class="space-y-1.5">
          <Label for="wazuh-notify" class="flex items-center gap-1.5">
            {t('libreworkspace.wazuh.notifyLevel')}
            <InfoHint text={t('libreworkspace.wazuh.notifyLevelHint')} />
          </Label>
          <Input id="wazuh-notify" type="number" min="0" max="16" step="1" bind:value={settings.notify_level} />
        </div>
      </div>
      <div class="flex justify-end gap-2">
        <Button type="submit" disabled={saving}>{t('libreworkspace.wazuh.save')}</Button>
      </div>
    </form>
  </SettingsSection>
{/if}
