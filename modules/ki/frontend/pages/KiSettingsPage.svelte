<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadSettings, saveSettings, type ActiveProvider, type KiLimits } from '../api';
  import { kiState } from '../session.svelte';
  import UsageSection from '../components/UsageSection.svelte';

  /**
   * Welche Verbindung der Chat nimmt - nur für Administratoren. Die Verbindung selbst (Adresse,
   * Schlüssel, Vorgabe-Modell) steht unter Einstellungen → Verbindungen, Art „KI“. Darunter, welcher
   * Anbieter für das eigene Konto gilt (`providers.py`) - ohne Adresse und Schlüssel. Dann die
   * Grenzen (KI 1.0, `limits.py`) und der Verbrauch je Konto.
   */
  const LIMITS: (keyof KiLimits)[] = ['history_chars', 'answer_seconds', 'daily_requests', 'daily_tokens'];
  let limits = $state<Record<keyof KiLimits, string>>({ history_chars: '', answer_seconds: '', daily_requests: '', daily_tokens: '' });
  let usage = $state<{ reload: () => Promise<void> }>();

  function showLimits(values: KiLimits) {
    limits = Object.fromEntries(LIMITS.map((name) => [name, String(values[name])])) as Record<keyof KiLimits, string>;
  }
  let connectionId = $state('');
  let active = $state<ActiveProvider | null>(null);
  let activeText = $derived(active ? [active.label, active.detail].filter(Boolean).join(' · ') : t('ki.settings.activeNone'));
  let loaded = $state(false);
  let saving = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      const settings = await loadSettings();
      ({ connection_id: connectionId, active } = settings);
      showLimits(settings.limits);
      loaded = true;
    } catch (error) {
      toast.error((error as Error).message);
    }
  });

  async function save() {
    const wanted = LIMITS.map((name) => [name, limits[name].trim()] as const);
    if (wanted.some(([, value]) => !/^\d+$/.test(value))) {
      toast.error(t('ki.usage.invalid'));
      return;
    }
    saving = true;
    try {
      const settings = await saveSettings({
        connection_id: connectionId,
        limits: Object.fromEntries(wanted.map(([name, value]) => [name, Number(value)]))
      });
      ({ connection_id: connectionId, active } = settings);
      showLimits(settings.limits);
      await kiState.refreshStatus();
      await usage?.reload();
      toast.success(t('ki.settings.saved'));
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      saving = false;
    }
  }
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('ki.settings.title')}</h1>
      <Button onclick={save} disabled={saving || !loaded}>{t('common.save')}</Button>
    </div>
    {#if !loaded}
      <Skeleton class="h-32 w-full" />
    {:else}
      <SettingsSection title={t('ki.settings.connection')} description={t('ki.settings.connectionHint')}>
        <div class="space-y-4">
          <ConnectionPicker kind="ki" label={t('ki.connection.kind')} bind:value={connectionId} />
          <div class="flex items-center gap-2 text-sm">
            <Hint text={t('ki.settings.activeHint')}>
              <span
                class="inline-block size-2.5 shrink-0 rounded-full {active ? 'bg-success' : 'bg-muted-foreground/40'}"
                role="img"
                aria-label={activeText}
              ></span>
            </Hint>
            <span class="text-muted-foreground">{t('ki.settings.active')}:</span>
            <span class="font-medium" data-testid="ki-active-provider">{activeText}</span>
          </div>
        </div>
      </SettingsSection>
      <SettingsSection title={t('ki.limits.title')} description={t('ki.limits.hint')}>
        <div class="grid gap-4 sm:grid-cols-2">
          {#each LIMITS as name (name)}
            <div class="space-y-1.5">
              <Label for="ki-limit-{name}" class="inline-flex items-center gap-1.5">
                {t(`ki.limits.${name}`)}<InfoHint text={t(`ki.limits.${name}Hint`)} />
              </Label>
              <Input id="ki-limit-{name}" inputmode="numeric" pattern="[0-9]*" class="h-9" bind:value={limits[name]} />
            </div>
          {/each}
        </div>
      </SettingsSection>
      <UsageSection bind:this={usage} />
      <ModuleExtensions module="ki" />
    {/if}
  </div>
</PageShell>
