<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { RefreshCw } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadFrappeCrmSettings, saveFrappeCrmSettings, syncNow, type FrappeCrmSettings } from './api';

  /**
   * Frappe CRM einrichten (Platz `crm.settings`): Verbindung und wie oft abgeglichen wird; dazu,
   * wie viel schon drüben ist. Gespeichert wird mit einem Knopf.
   */

  const INTERVALS = [1, 2, 5, 10, 15, 30, 60];

  let settings = $state<FrappeCrmSettings | null>(null);
  let saving = $state(false);
  let syncing = $state(false);
  let draft = $state({ connection_id: '', interval_minutes: 5 });

  onMount(async () => {
    try {
      settings = await loadFrappeCrmSettings();
      draft = { connection_id: settings.connection_id, interval_minutes: settings.interval_minutes };
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  async function save() {
    saving = true;
    try {
      settings = await saveFrappeCrmSettings(draft);
      toast.success(t('crm.frappe_crm.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function sync() {
    syncing = true;
    try {
      const result = await syncNow();
      settings = result;
      if (result.run.state === 'done') toast.success(t('crm.frappe_crm.synced', { result: result.run.result ?? '' }));
      else toast.error(result.run.error || t('crm.frappe_crm.syncFailed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      syncing = false;
    }
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
  let ready = $derived(Boolean(settings?.connection_id));
</script>

{#if !settings}
  <Skeleton class="h-48 w-full" />
{:else}
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-lg font-semibold tracking-tight">{t('crm.frappe_crm.title')}</h2>
      <div class="flex gap-2">
        <Hint text={t('crm.frappe_crm.syncNow')}>
          <Button variant="ghost" size="icon" onclick={sync} disabled={!ready || syncing} aria-label={t('crm.frappe_crm.syncNow')}>
            <RefreshCw size={16} class={syncing ? 'animate-spin' : ''} />
          </Button>
        </Hint>
        <Button onclick={save} disabled={saving}>{t('common.save')}</Button>
      </div>
    </div>

    <SettingsSection title={t('crm.frappe_crm.connection.title')} description={t('crm.frappe_crm.connection.hint')}>
      <ConnectionPicker kind="frappe" label={t('crm.frappe_crm.connection.frappe')} bind:value={draft.connection_id} />
    </SettingsSection>

    <SettingsSection title={t('crm.frappe_crm.sync.title')} description={t('crm.frappe_crm.sync.hint')}>
      <div class="space-y-4">
        <div class="space-y-1.5">
          <Label for="frappe-crm-interval">{t('crm.frappe_crm.interval')}</Label>
          <select id="frappe-crm-interval" class={selectClass} bind:value={draft.interval_minutes}>
            {#each INTERVALS as minutes (minutes)}<option value={minutes}>{t('crm.frappe_crm.minutes', { count: minutes })}</option>{/each}
          </select>
        </div>
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt class="text-muted-foreground">{t('crm.frappe_crm.mirrored')}</dt>
          <dd>{t('crm.frappe_crm.mirroredValue', {
            organizations: settings.mirrored.organization,
            contacts: settings.mirrored.contact,
            deals: settings.mirrored.deal ?? 0,
            activities: settings.mirrored.activity ?? 0
          })}</dd>
          {#if settings.last_report.rejected}
            <dt class="text-muted-foreground">{t('crm.frappe_crm.rejected')}</dt>
            <dd>
              {t('crm.frappe_crm.rejectedValue', { count: settings.last_report.rejected })}
              {#each settings.last_report.examples ?? [] as example (example.id)}
                <span class="block text-xs text-muted-foreground"><RecordNumber value={example.display_id} /> {example.name}: {example.error}</span>
              {/each}
            </dd>
          {/if}
          <dt class="text-muted-foreground">{t('crm.frappe_crm.lastSync')}</dt>
          <dd>{settings.last_sync_at ? new Date(settings.last_sync_at).toLocaleString(language.locale) : '–'}</dd>
          {#if settings.pending}
            <dt class="text-muted-foreground">{t('crm.frappe_crm.pending')}</dt><dd>{settings.pending}</dd>
          {/if}
        </dl>
        {#if settings.last_error}<p class="text-sm text-destructive">{settings.last_error}</p>{/if}
      </div>
    </SettingsSection>
  </div>
{/if}
