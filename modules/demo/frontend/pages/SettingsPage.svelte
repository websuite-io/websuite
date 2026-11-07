<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { getState, saveSettings, type DemoState } from '../api';

  /** Nachts zurücksetzen, Zugänge auf der Anmeldeseite, Erweiterungen (Platz `demo.settings`). */
  let info = $state<DemoState | null>(null);
  let failed = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      info = await getState();
    } catch {
      failed = true;
    }
  });

  async function save(body: { nightly?: boolean; reset_hour?: number; login_hint?: boolean }) {
    try {
      info = await saveSettings(body);
      toast.success(t('demo.settings.saved'));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      info = await getState().catch(() => info);
    }
  }

  function setHour(event: Event) {
    const hour = Number((event.currentTarget as HTMLInputElement).value);
    if (Number.isInteger(hour) && hour >= 0 && hour <= 23) void save({ reset_hour: hour });
  }

  let filled = $derived(modules.contributions('demo.settings').length > 0);
</script>

<svelte:head><title>{t('demo.settings.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('demo.settings.title')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('demo.adminOnly')}</p>
    {:else if failed}
      <p class="text-sm text-destructive">{t('demo.loadFailed')}</p>
    {:else}
      {#if info?.demo}
        <SettingsSection title={t('demo.title')}>
          <div class="flex flex-wrap items-center gap-x-6 gap-y-3">
            <div class="flex items-center gap-2">
              <Switch id="demo-nightly" checked={info.nightly} onCheckedChange={(on) => save({ nightly: on })} />
              <Label for="demo-nightly">{t('demo.settings.nightly')}</Label>
              <InfoHint text={t('demo.settings.nightlyHint')} />
            </div>
            <div class="flex items-center gap-2">
              <Label for="demo-hour">{t('demo.settings.hour')}</Label>
              <Input id="demo-hour" type="number" min="0" max="23" class="w-20" value={info.reset_hour} disabled={!info.nightly} onchange={setHour} />
            </div>
          </div>
          <div class="flex items-center gap-2">
            <Switch id="demo-login" checked={info.login_hint} onCheckedChange={(on) => save({ login_hint: on })} />
            <Label for="demo-login">{t('demo.settings.loginHint')}</Label>
            <InfoHint text={t('demo.settings.loginHintHint')} />
          </div>
        </SettingsSection>
      {:else if info}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('demo.settings.notDemo')}</div>
      {/if}
      <ModuleExtensions module="demo" />
      {#if filled}
        <Contributions name="demo.settings" />
      {/if}
    {/if}
  </div>
</PageShell>
