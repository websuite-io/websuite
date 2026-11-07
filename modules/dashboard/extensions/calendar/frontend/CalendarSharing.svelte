<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadSharing, saveSharing, type Calendar } from './sharing';

  /**
   * Welche Kalender alle Konten sehen (Platz `core.settings.connections`, nur Administratoren). Ohne
   * Freigabe sieht ein Konto ohne Adminrecht keinen - die Verbindung liest mit dem Zugang eines
   * Nextcloud-Benutzers.
   */
  let calendars = $state<Calendar[] | null>(null);
  let saved = $state<string[]>([]);
  let chosen = $state<string[]>([]);
  let saving = $state(false);

  onMount(async () => {
    try {
      ({ calendars, shared: saved } = await loadSharing());
      chosen = [...saved];
    } catch (e) {
      toast.error((e as Error).message);
    }
  });

  /** Ein Haken speichert sofort (wie andere Schalter); bei Fehler zurück auf den letzten Stand. */
  async function toggle(value: string, on: boolean) {
    chosen = on ? [...chosen, value] : chosen.filter((v) => v !== value);
    saving = true;
    try {
      saved = await saveSharing(chosen);
      chosen = [...saved];
      toast.success(t('dashboard.calendar.sharing.saved'));
    } catch (e) {
      chosen = [...saved];
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  let several = $derived(new Set((calendars ?? []).map((b) => b.connection)).size > 1);
</script>

{#if !calendars}
  <Skeleton class="h-32 w-full" />
{:else}
    <SettingsSection title={t('dashboard.calendar.sharing.calendars')} description={t('dashboard.calendar.sharing.hint')}>
      {#if calendars.length === 0}
        <p class="text-sm text-muted-foreground">{t('dashboard.calendar.sharing.empty')}</p>
      {:else}
        <ul class="space-y-2">
          {#each calendars as entry (entry.value)}
            <li class="flex items-center gap-2">
              <Checkbox id="calendar-share-{entry.value}" checked={chosen.includes(entry.value)} disabled={saving}
                onCheckedChange={(on) => toggle(entry.value, on === true)} />
              <Label for="calendar-share-{entry.value}" class="font-normal">
                {several ? `${entry.label} · ${entry.connection}` : entry.label}
              </Label>
            </li>
          {/each}
        </ul>
      {/if}
    </SettingsSection>
{/if}
