<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { cockpit } from './cockpit.svelte';
  import StatusDot from './StatusDot.svelte';

  /**
   * Die Adresse von Cockpit (Platz `libreworkspace.settings`, nur Administratoren). Speichern fragt
   * nach frischer Anmeldung; nur `https://`. Zugangsdaten zu Cockpit gibt es hier bewusst nicht.
   */
  let url = $state('');
  let loaded = $state(false);
  let saving = $state(false);

  onMount(async () => {
    try {
      url = (await cockpit.ensure(true))?.url ?? '';
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      loaded = true;
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    try {
      const saved = await cockpit.save(url.trim());
      url = saved.url;
      toast.success(saved.url ? t('libreworkspace.cockpit.saved') : t('libreworkspace.cockpit.removed'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }
</script>

{#if !loaded}
  <Skeleton class="h-32 w-full" />
{:else}
  <SettingsSection title={t('libreworkspace.cockpit.title')} description={t('libreworkspace.cockpit.settingsHint')}>
    <form class="space-y-4" onsubmit={save}>
      <div class="space-y-1.5">
        <Label for="cockpit-url" class="flex items-center gap-2">
          {t('libreworkspace.cockpit.url')}
          <StatusDot info={cockpit.info} />
        </Label>
        <Input id="cockpit-url" bind:value={url} placeholder="https://cockpit.example.org" autocomplete="off" inputmode="url" />
      </div>
      <div class="flex justify-end gap-2">
        <Button type="submit" disabled={saving}>{t('libreworkspace.cockpit.save')}</Button>
      </div>
    </form>
  </SettingsSection>
{/if}
