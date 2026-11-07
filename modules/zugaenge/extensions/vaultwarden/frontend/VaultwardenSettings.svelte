<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Plug } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { loadConnections, type ConnectionKind } from '#core/api/connections.ts';
  import ConnectionDialog from '#core/platform/connections/ConnectionDialog.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadFoundVaultwarden, loadVaultwardenSettings, saveVaultwardenSettings, type FoundVaultwarden, type VaultwardenSettings } from './api';

  /**
   * Welche Verbindung zu Vaultwarden gilt (Platz `zugaenge.settings`). Gespeichert wird beim
   * Wählen. Läuft Vaultwarden auf diesem Server (Libre Workspace), steht es oben mit „Verbinden“.
   */
  let settings = $state<VaultwardenSettings | null>(null);
  let connectionId = $state('');
  let found = $state<FoundVaultwarden[]>([]);
  let kinds = $state<ConnectionKind[]>([]);
  let dialogOpen = $state(false);
  let preset = $state<FoundVaultwarden | null>(null);
  /** Neu zeichnen, damit die Auswahl eine eben angelegte Verbindung kennt. */
  let pickerKey = $state(0);

  onMount(async () => {
    try {
      settings = await loadVaultwardenSettings();
      connectionId = settings.connection_id;
    } catch (e) {
      toast.error((e as Error).message);
      return;
    }
    found = await loadFoundVaultwarden().catch(() => []);
    kinds = (await loadConnections().catch(() => null))?.kinds ?? [];
  });

  async function choose(id: string) {
    try {
      settings = await saveVaultwardenSettings(id);
      connectionId = settings.connection_id;
      toast.success(t('zugaenge.vaultwarden.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
      connectionId = settings?.connection_id ?? '';
    }
  }

  async function connected(id: string) {
    pickerKey += 1;
    found = await loadFoundVaultwarden().catch(() => found);
    if (id) await choose(id);
  }

  let open = $derived(found.filter((app) => !app.connected));
</script>

<SettingsSection title={t('zugaenge.vaultwarden.settings.title')} description={t('zugaenge.vaultwarden.settings.hint')}>
  {#if !settings}
    <Skeleton class="h-16 w-full" />
  {:else}
    <div class="space-y-4">
      {#each open as app (app.url)}
        <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-muted/40 p-3">
          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <p class="truncate text-sm font-medium">{t('zugaenge.vaultwarden.found', { label: app.label })}</p>
              <InfoHint text={t('zugaenge.vaultwarden.found.hint')} />
            </div>
            <p class="truncate text-xs text-muted-foreground">{app.url}</p>
          </div>
          <Button variant="outline" size="sm" disabled={!kinds.length} onclick={() => { preset = app; dialogOpen = true; }}>
            <Plug size={16} class="mr-1" />{t('zugaenge.vaultwarden.found.connect')}
          </Button>
        </div>
      {/each}
      {#key pickerKey}
        <ConnectionPicker kind="vaultwarden" label={t('zugaenge.vaultwarden.connection.vaultwarden')} bind:value={connectionId} onchange={choose} />
      {/key}
    </div>
  {/if}
</SettingsSection>

{#if kinds.length}
  <ConnectionDialog
    bind:open={dialogOpen}
    {kinds}
    kind="vaultwarden"
    url={preset?.url ?? ''}
    label={preset?.label ?? ''}
    onsaved={(_overview, id) => connected(id)}
  />
{/if}
