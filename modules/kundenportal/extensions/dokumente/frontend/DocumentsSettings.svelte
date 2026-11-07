<!--
  „Dokumente im Portal“ in CRM → Einstellungen → Kunden-Portal (Platz `kundenportal.settings`): ob
  Kunden selbst Dateien hochladen dürfen und ob das Portal den Nextcloud-Ordner der Organisation zeigt
  (welcher Unterordner, wohin Uploads gehen) - je Unternehmen, ändern nur Admins.
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadDocumentSettings, saveDocumentSettings, type DocumentSettings } from './documents';

  let companyId = $state('');
  let value = $state<DocumentSettings | null>(null);
  let folder = $state('');
  let uploadFolder = $state('');
  let busy = $state(false);
  let attempt = $state(0);

  function take(answer: DocumentSettings) {
    value = answer;
    folder = answer.nextcloud_folder;
    uploadFolder = answer.nextcloud_upload_folder;
  }

  $effect(() => {
    void companyId;
    loadDocumentSettings(companyId)
      .then(take)
      .catch(() => (value = null));
  });

  async function save(changes: Partial<Omit<DocumentSettings, 'company_id'>>, message: string) {
    busy = true;
    try {
      take(await saveDocumentSettings(changes, companyId));
      toast.success(message);
    } catch (e) {
      toast.error((e as Error).message);
      if (value) take(value);
      attempt += 1;
    } finally {
      busy = false;
    }
  }

  function saveFolder(name: 'nextcloud_folder' | 'nextcloud_upload_folder', text: string) {
    if (!value || text.trim() === value[name]) return;
    void save({ [name]: text }, t('kundenportal.dokumente.settings.saved'));
  }
</script>

{#if value !== null}
  <SettingsSection title={t('kundenportal.dokumente.settings.title')}>
    <div class="space-y-4">
      <CompanyField bind:value={companyId} id="kp-doc-settings-company" />
      <div class="flex items-center gap-2">
        <span class="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
          <label for="kp-doc-upload">{t('kundenportal.dokumente.settings.customerUpload')}</label>
          <InfoHint text={t('kundenportal.dokumente.settings.customerUploadHint')} />
        </span>
        {#key `${value.customer_upload}-${attempt}`}
          <Switch
            id="kp-doc-upload"
            checked={value.customer_upload}
            disabled={busy}
            onCheckedChange={(next) =>
              save({ customer_upload: next }, t(next ? 'kundenportal.dokumente.settings.on' : 'kundenportal.dokumente.settings.off'))}
          />
        {/key}
      </div>
      <div class="flex items-center gap-2">
        <span class="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
          <label for="kp-doc-nextcloud">{t('kundenportal.dokumente.settings.nextcloud')}</label>
          <InfoHint text={t('kundenportal.dokumente.settings.nextcloudHint')} />
        </span>
        {#key `${value.nextcloud}-${attempt}`}
          <Switch
            id="kp-doc-nextcloud"
            checked={value.nextcloud}
            disabled={busy}
            onCheckedChange={(next) => save({ nextcloud: next }, t('kundenportal.dokumente.settings.saved'))}
          />
        {/key}
      </div>
      {#if value.nextcloud}
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="space-y-1.5">
            <Label for="kp-doc-folder" class="flex items-center gap-1">
              {t('kundenportal.dokumente.settings.folder')}<InfoHint text={t('kundenportal.dokumente.settings.folderHint')} />
            </Label>
            <Input
              id="kp-doc-folder"
              bind:value={folder}
              maxlength={100}
              placeholder="Freigegeben"
              disabled={busy}
              onchange={() => saveFolder('nextcloud_folder', folder)}
            />
          </div>
          <div class="space-y-1.5">
            <Label for="kp-doc-upload-folder" class="flex items-center gap-1">
              {t('kundenportal.dokumente.settings.uploadFolder')}<InfoHint text={t('kundenportal.dokumente.settings.uploadFolderHint')} />
            </Label>
            <Input
              id="kp-doc-upload-folder"
              bind:value={uploadFolder}
              maxlength={100}
              placeholder="Vom Kunden"
              disabled={busy}
              onchange={() => saveFolder('nextcloud_upload_folder', uploadFolder)}
            />
          </div>
        </div>
      {/if}
    </div>
  </SettingsSection>
{/if}
