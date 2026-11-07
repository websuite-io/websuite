<script lang="ts">
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { ExternalLink, Plug, Wand } from '@lucide/svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { loadConnections, type ConnectionKind } from '#core/api/connections.ts';
  import AppAccountDialog from '#core/platform/apps/AppAccountDialog.svelte';
  import AppTemplateInstall from '#core/platform/apps/AppTemplateInstall.svelte';
  import ConnectionDialog from '#core/platform/connections/ConnectionDialog.svelte';
  import ConnectionPicker from '#core/platform/connections/ConnectionPicker.svelte';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    loadActivepiecesSettings,
    loadFoundActivepieces,
    saveActivepiecesSettings,
    setupActivepieces,
    type ActivepiecesSettings,
    type FoundActivepieces
  } from './api';

  /**
   * Activepieces einrichten (Platz `automationen.settings`): welche Verbindung gilt. Gespeichert wird
   * beim Wählen. Läuft Activepieces auf diesem Server (Libre Workspace), steht es oben: „Einrichten“
   * legt bei einem frisch installierten das erste Konto an und verbindet, „Verbinden“ trägt nur die
   * Adresse ein. Fehlt es, installiert „Activepieces installieren“ es über Libre Workspace.
   */
  let settings = $state<ActivepiecesSettings | null>(null);
  let connectionId = $state('');
  let found = $state<FoundActivepieces[]>([]);
  let kinds = $state<ConnectionKind[]>([]);
  let dialogOpen = $state(false);
  let preset = $state<FoundActivepieces | null>(null);
  let setupFor = $state<FoundActivepieces | null>(null);
  let setupOpen = $state(false);
  /** Neu zeichnen, damit die Auswahl eine eben angelegte Verbindung kennt. */
  let pickerKey = $state(0);

  onMount(async () => {
    try {
      settings = await loadActivepiecesSettings();
      connectionId = settings.connection_id;
    } catch (e) {
      toast.error((e as Error).message);
      return;
    }
    found = await loadFoundActivepieces().catch(() => []);
    kinds = (await loadConnections().catch(() => null))?.kinds ?? [];
  });

  let openUrl = $derived(safeWebUrl(settings?.url));
  let open = $derived(found.filter((app) => !app.connected));

  async function choose(id: string) {
    try {
      settings = await saveActivepiecesSettings(id);
      connectionId = settings.connection_id;
      toast.success(t('automationen.activepieces.settings.saved'));
    } catch (e) {
      toast.error((e as Error).message);
      connectionId = settings?.connection_id ?? '';
    }
  }

  async function connected(id: string) {
    pickerKey += 1;
    found = await loadFoundActivepieces().catch(() => found);
    if (id) await choose(id);
  }

  async function setup(account: { email: string; password: string }) {
    if (!setupFor) return;
    settings = await setupActivepieces(setupFor.url, account);
    connectionId = settings.connection_id;
    await connected('');
  }
</script>

<SettingsSection title={t('automationen.activepieces.settings.title')} description={t('automationen.activepieces.settings.hint')}>
  {#if !settings}
    <Skeleton class="h-24 w-full" />
  {:else}
    <div class="space-y-4">
      {#each open as app (app.url)}
        <div class="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-muted/40 p-3">
          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <p class="truncate text-sm font-medium">{t('automationen.activepieces.found', { label: app.label })}</p>
              <InfoHint text={t('automationen.activepieces.found.hint')} />
            </div>
            <p class="truncate text-xs text-muted-foreground">{app.url}</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onclick={() => { setupFor = app; setupOpen = true; }}>
              <Wand size={16} class="mr-1" />{t('automationen.activepieces.found.setup')}
            </Button>
            <Button variant="ghost" size="sm" disabled={!kinds.length} onclick={() => { preset = app; dialogOpen = true; }}>
              <Plug size={16} class="mr-1" />{t('automationen.activepieces.found.connect')}
            </Button>
          </div>
        </div>
      {/each}
      {#key pickerKey}
        <ConnectionPicker kind="activepieces" label={t('automationen.activepieces.connection.activepieces')} bind:value={connectionId} onchange={choose} />
      {/key}
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt class="text-muted-foreground">{t('automationen.activepieces.settings.credential')}</dt>
        <dd>{settings.has_credential ? t('automationen.activepieces.settings.credentialYes') : t('automationen.activepieces.settings.credentialNo')}</dd>
      </dl>
      {#if openUrl}
        <div class="flex flex-wrap gap-2">
          <Button variant="outline" href={openUrl} target="_blank" rel="noopener noreferrer">
            <ExternalLink size={16} class="mr-1" />{t('automationen.activepieces.settings.open')}
          </Button>
        </div>
      {:else if !found.length}
        <AppTemplateInstall template="activepieces" name="Activepieces" oninstalled={() => connected('')} />
      {/if}
    </div>
  {/if}
</SettingsSection>

{#if kinds.length}
  <ConnectionDialog
    bind:open={dialogOpen}
    {kinds}
    kind="activepieces"
    url={preset?.url ?? ''}
    label={preset?.label ?? ''}
    onsaved={(_overview, id) => connected(id)}
  />
{/if}

<AppAccountDialog bind:open={setupOpen} name="Activepieces" onsubmit={setup} />
