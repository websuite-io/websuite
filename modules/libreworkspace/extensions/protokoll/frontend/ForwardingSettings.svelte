<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadForwarding, saveForwardingSettings } from './forwarding';

  /**
   * Schwelle für den Alarm „Weitergabe hängt“ (Platz `libreworkspace.settings`, nur
   * Administratoren, Speichern mit frischer Anmeldung). Das Ziel selbst stellt nur
   * `websuite-host protokoll --weiterleiten` auf dem Server ein.
   */
  let minutes = $state<number | null>(null);
  let saving = $state(false);

  onMount(async () => {
    try {
      minutes = (await loadForwarding()).settings.stuck_minutes;
    } catch (e) {
      toast.error((e as Error).message);
      minutes = 15;
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (minutes == null) return;
    saving = true;
    try {
      minutes = (await saveForwardingSettings(Number(minutes))).stuck_minutes;
      toast.success(t('libreworkspace.protokoll.forwarding.saved'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }
</script>

{#if minutes == null}
  <Skeleton class="h-24 w-full" />
{:else}
  <SettingsSection title={t('libreworkspace.protokoll.forwarding.title')} description={t('libreworkspace.protokoll.forwarding.settingsHint')}>
    <form class="space-y-4" onsubmit={save}>
      <div class="space-y-1.5 sm:max-w-xs">
        <Label for="forwarding-minutes">{t('libreworkspace.protokoll.forwarding.minutes')}</Label>
        <Input id="forwarding-minutes" type="number" min="5" max="1440" step="1" bind:value={minutes} />
      </div>
      <div class="flex justify-end gap-2">
        <Button type="submit" disabled={saving}>{t('libreworkspace.protokoll.forwarding.save')}</Button>
      </div>
    </form>
  </SettingsSection>
{/if}
