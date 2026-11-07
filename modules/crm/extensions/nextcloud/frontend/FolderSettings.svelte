<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadFolderSettings, saveFolderSettings, type FolderSettings } from './api';

  /**
   * Nextcloud-Ordner einrichten (Platz `crm.settings`, nur Administratoren): der Wurzelordner, unter
   * dem jeder Ordner einer Organisation liegen muss. Leer: keine Einschränkung.
   */
  let settings = $state<FolderSettings | null>(null);
  let root = $state('');
  let saving = $state(false);

  onMount(async () => {
    try {
      settings = await loadFolderSettings();
      root = settings.root;
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  /** Speichert beim Verlassen des Felds oder mit Enter, wenn sich etwas geändert hat. */
  async function save() {
    if (!settings || root.trim() === settings.root) return;
    saving = true;
    try {
      settings = await saveFolderSettings({ root: root.trim() });
      root = settings.root;
      toast.success(t('crm.nextcloud.settings.saved'));
    } catch (e) {
      root = settings?.root ?? '';
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }
</script>

{#if !settings}
  <Skeleton class="h-32 w-full" />
{:else}
    <SettingsSection title={t('crm.nextcloud.settings.root')} description={t('crm.nextcloud.settings.rootHint')}>
      <div class="space-y-1.5">
        <Label for="nextcloud-root">{t('crm.nextcloud.settings.root')}</Label>
        <Input id="nextcloud-root" bind:value={root} placeholder={t('crm.nextcloud.settings.placeholder')} maxlength={400} disabled={saving}
          onchange={save} onkeydown={(e) => e.key === 'Enter' && save()} />
      </div>
    </SettingsSection>
{/if}
