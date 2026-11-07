<script lang="ts">
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import CompanyField from '#core/shell/CompanyField.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadPortalKiSettings, savePortalKiSettings, type PortalKiSettings } from './api';

  /**
   * Die Einstellungen der KI im Portal (Platz `kundenportal.settings`, in den Einstellungen des CRM,
   * nur für Admins): an/aus (ab Werk aus), der Text „Antworten für Kunden“ und die Tageslimits je
   * Zugang und je Organisation.
   * Der Schalter wirkt sofort; Text und Limit mit „Speichern“. „Antworten für Kunden“ gelten je
   * Unternehmen (Core 1.3.5, Stufe 4) - das gewählte; unter „Alle“ wählt man es hier.
   */
  let settings = $state<PortalKiSettings | null>(null);
  let knowledge = $state('');
  let dailyLimit = $state(30);
  let organizationLimit = $state(100);
  let busy = $state(false);
  let attempt = $state(0);
  /** Unter „Alle“: wessen „Antworten für Kunden“ - sonst leer, dann gilt das gewählte Unternehmen. */
  let companyId = $state('');

  const dirty = $derived(
    settings !== null &&
      (knowledge !== settings.knowledge || dailyLimit !== settings.daily_limit || organizationLimit !== settings.organization_daily_limit)
  );

  $effect(() => {
    const id = companyId;
    loadPortalKiSettings(id)
      .catch(() => null)
      .then((found) => {
        settings = found;
        if (found) discard();
      });
  });

  function discard() {
    if (!settings) return;
    knowledge = settings.knowledge;
    dailyLimit = settings.daily_limit;
    organizationLimit = settings.organization_daily_limit;
  }

  async function setEnabled(ask_enabled: boolean) {
    busy = true;
    try {
      settings = await savePortalKiSettings({ ask_enabled, ...(companyId ? { company_id: companyId } : {}) });
      toast.success(t(ask_enabled ? 'kundenportal.ki.settings.on' : 'kundenportal.ki.settings.off'));
    } catch (e) {
      toast.error((e as Error).message);
      attempt += 1;
    } finally {
      busy = false;
    }
  }

  async function save() {
    busy = true;
    try {
      settings = await savePortalKiSettings({
        ...(companyId ? { company_id: companyId } : {}),
        knowledge,
        daily_limit: Number(dailyLimit),
        organization_daily_limit: Number(organizationLimit)
      });
      discard();
      toast.success(t('kundenportal.ki.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

{#if settings}
  <SettingsSection title={t('kundenportal.ki.settings.title')} description={t('kundenportal.ki.settings.description')} {dirty} ondiscard={discard}>
    <div class="space-y-4">
      <div class="flex items-center gap-2">
        <span class="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
          <label for="kundenportal-ki-enabled">{t('kundenportal.ki.settings.enabled')}</label>
          <InfoHint text={t('kundenportal.ki.settings.enabledHint')} />
        </span>
        {#key `${settings.ask_enabled}-${attempt}`}
          <Switch id="kundenportal-ki-enabled" checked={settings.ask_enabled} disabled={busy} onCheckedChange={(value) => setEnabled(value)} />
        {/key}
      </div>
      {#if !settings.ready}
        <p class="text-sm text-muted-foreground">{t('kundenportal.ki.settings.notReady')}</p>
      {/if}
      <CompanyField bind:value={companyId} id="kundenportal-ki-company" />
      <div class="space-y-1.5">
        <Label for="kundenportal-ki-knowledge" class="flex items-center gap-1.5">
          {t('kundenportal.ki.settings.knowledge')}
          <InfoHint text={t('kundenportal.ki.settings.knowledgeHint')} />
        </Label>
        <Textarea id="kundenportal-ki-knowledge" rows={8} bind:value={knowledge} maxlength={6000} placeholder={t('kundenportal.ki.settings.knowledgePlaceholder')} />
      </div>
      <div class="space-y-1.5">
        <Label for="kundenportal-ki-limit" class="flex items-center gap-1.5">
          {t('kundenportal.ki.settings.dailyLimit')}
          <InfoHint text={t('kundenportal.ki.settings.dailyLimitHint')} />
        </Label>
        <Input id="kundenportal-ki-limit" type="number" min={1} max={500} bind:value={dailyLimit} class="w-32" />
      </div>
      <div class="space-y-1.5">
        <Label for="kundenportal-ki-org-limit" class="flex items-center gap-1.5">
          {t('kundenportal.ki.settings.organizationLimit')}
          <InfoHint text={t('kundenportal.ki.settings.organizationLimitHint')} />
        </Label>
        <Input id="kundenportal-ki-org-limit" type="number" min={1} max={5000} bind:value={organizationLimit} class="w-32" />
      </div>
      <div class="flex gap-2">
        <Button onclick={save} disabled={busy || !dirty}>{t('kundenportal.ki.settings.save')}</Button>
      </div>
    </div>
  </SettingsSection>
{/if}
