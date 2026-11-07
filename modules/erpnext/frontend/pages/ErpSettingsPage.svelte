<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { companies } from '#core/shell/companies.svelte.ts';
  import CompanyMapping from '../components/CompanyMapping.svelte';
  import { loadErpSettings, saveErpSettings, type ErpSettings } from '../lib/api';

  /**
   * Verbindung zu ERPNext (Art `frappe`, leer: die des Moduls Frappe) und - ab zwei Unternehmen - die
   * Company in ERPNext je Unternehmen (Stufe 5). Nur für Administratoren.
   */
  let settings = $state<ErpSettings | null>(null);
  let draft = $state({ connection_id: '' });

  $effect(() => companies.ensure());
  let saving = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      settings = await loadErpSettings();
      draft = { connection_id: settings.connection_id };
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  async function save() {
    saving = true;
    try {
      settings = await saveErpSettings(draft);
      toast.success(t('erpnext.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('erpnext.settings.title')}</h1>
      <Button onclick={save} disabled={saving || !settings}>{t('common.save')}</Button>
    </div>
    {#if !settings}
      <Skeleton class="h-40 w-full" />
    {:else}
      <SettingsSection title={t('erpnext.settings.connection')} description={t('erpnext.settings.connectionHint')}>
        <div class="space-y-4">
          <ConnectionPicker kind="frappe" label={t('erpnext.connection.erpnext')} bind:value={draft.connection_id} />
          <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
            <dt class="text-muted-foreground">{t('erpnext.settings.source')}</dt>
            <dd>{t(settings.connection_id ? 'erpnext.settings.sourceOwn' : settings.configured ? 'erpnext.settings.sourceFrappe' : 'erpnext.settings.sourceNone')}</dd>
            <dt class="text-muted-foreground">{t('erpnext.settings.linked')}</dt><dd>{settings.linked}</dd>
            <dt class="text-muted-foreground">{t('erpnext.settings.lastSync')}</dt>
            <dd>{settings.last_sync_at ? new Date(settings.last_sync_at).toLocaleString(language.locale) : '–'}</dd>
          </dl>
          {#if settings.last_error}<p class="text-sm text-destructive">{settings.last_error}</p>{/if}
        </div>
      </SettingsSection>
      <!-- Erst ab zwei Unternehmen (oder wenn schon zugeordnet ist) - mit einem bleibt alles wie vorher. -->
      {#if companies.several && settings.configured}
        <CompanyMapping />
      {/if}
    {/if}
  </div>
</PageShell>
