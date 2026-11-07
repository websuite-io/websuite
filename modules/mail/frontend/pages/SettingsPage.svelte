<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadMailSettings, saveMailSettings } from '../api';

  /** Einstellungen: Abstand des Abrufs, Erweiterungen schalten, ihre Einstellungen (`mail.settings`). */
  let minutes = $state('5');
  let saved = $state('5');
  let busy = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    if (!$currentUser?.is_staff) return;
    const data = await loadMailSettings().catch(() => null);
    if (data) minutes = saved = String(data.interval_minutes);
  });

  async function save() {
    busy = true;
    try {
      const data = await saveMailSettings(Number(minutes));
      saved = minutes = String(data.interval_minutes);
      toast.success(t('mail.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>{t('mail.settings.title')} · {t('mail.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('mail.settings.title')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('mail.settings.adminOnly')}</p>
    {:else}
      <SettingsSection title={t('mail.settings.fetch')} dirty={minutes !== saved} ondiscard={() => (minutes = saved)}>
        <div class="flex flex-wrap items-end gap-2">
          <div class="space-y-1.5">
            <Label for="mail-interval" class="inline-flex items-center gap-1.5">{t('mail.settings.interval')}<InfoHint text={t('mail.settings.interval.hint')} /></Label>
            <Input id="mail-interval" type="number" min="0" max="1440" class="w-32" bind:value={minutes} />
          </div>
          <Button onclick={save} disabled={busy || minutes === saved}>{t('mail.save')}</Button>
        </div>
      </SettingsSection>
      <ModuleExtensions module="mail" />
      <Contributions name="mail.settings" />
    {/if}
  </div>
</PageShell>
